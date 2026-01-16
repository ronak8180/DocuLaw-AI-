import os
import functools
from langchain_community.document_loaders import (
    PyPDFLoader, 
    TextLoader, 
    Docx2txtLoader, 
    UnstructuredExcelLoader
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough, RunnableParallel
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv

load_dotenv()

# Configuration
INDEX_DIRECTORY = "faiss_index"
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# --- Global Cache for Performance ---
_embeddings = None
_llm = None
_cached_vector_db = None

def get_embeddings():
    global _embeddings
    if _embeddings is None:
        print("Initializing HuggingFaceEmbeddings (This happens once)...")
        _embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    return _embeddings

def get_llm():
    global _llm
    if _llm is None:
        print("Initializing ChatGoogleGenerativeAI (This happens once)...")
        _llm = ChatGoogleGenerativeAI(
            model="gemini-3-flash-preview", 
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0
        )
    return _llm

def ingest_document(file_path):
    """
    Ingests a document (PDF, TXT, DOCX, XLSX), splits it into chunks, and stores embeddings in FAISS.
    Includes robustness checks for mislabeled files.
    """
    global _cached_vector_db
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    print(f"Ingesting document: {file_path}")
    ext = os.path.splitext(file_path)[1].lower()
    
    loader = None
    try:
        if ext == ".pdf":
            # Peek at the header to ensure it's a valid PDF
            with open(file_path, 'rb') as f:
                header = f.read(5)
                if header.startswith(b'%PDF-'):
                    print("Using PyPDFLoader...")
                    loader = PyPDFLoader(file_path)
                else:
                    print(f"File {file_path} has .pdf extension but missing PDF header. Falling back to TextLoader.")
                    loader = TextLoader(file_path, encoding="utf-8")
        elif ext == ".txt":
            print("Using TextLoader...")
            loader = TextLoader(file_path, encoding="utf-8")
        elif ext == ".docx":
            print("Using Docx2txtLoader...")
            loader = Docx2txtLoader(file_path)
        elif ext in [".xlsx", ".xls"]:
            print("Using UnstructuredExcelLoader...")
            loader = UnstructuredExcelLoader(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

        if not loader:
            raise ValueError(f"Failed to initialize loader for {file_path}")

        print("Loading document...")
        documents = loader.load()
        print(f"Loaded {len(documents)} document objects.")
    except Exception as e:
        # Final fallback: if ANY loader fails on a .pdf or .txt, try loading it as raw text
        if ext in [".pdf", ".txt"] and not isinstance(loader, TextLoader):
            try:
                print(f"Loader {type(loader).__name__} failed. Final fallback to TextLoader...")
                loader = TextLoader(file_path, encoding="utf-8")
                documents = loader.load()
                print(f"Fallback successful. Loaded {len(documents)} documents.")
            except:
                print(f"Final fallback failed: {e}")
                import traceback
                traceback.print_exc()
                raise
        else:
            print(f"Error during loading: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    texts = text_splitter.split_documents(documents)
    
    # Store in FAISS
    embeddings = get_embeddings()
    vector_db = FAISS.from_documents(texts, embeddings)
    vector_db.save_local(INDEX_DIRECTORY)
    
    # Invalidate cached vector DB so it reloads on next query
    _cached_vector_db = None
    
    return len(texts)

def get_qa_chain():
    """
    Returns a QA chain. Uses cached models and vector store if available.
    """
    global _cached_vector_db
    
    embeddings = get_embeddings()
    
    if _cached_vector_db is None:
        if not os.path.exists(INDEX_DIRECTORY):
           raise ValueError("Index not found. Please upload a document first.")
        print("Loading FAISS index from disk (Caching in memory)...")
        _cached_vector_db = FAISS.load_local(INDEX_DIRECTORY, embeddings, allow_dangerous_deserialization=True)
       
    retriever = _cached_vector_db.as_retriever(search_kwargs={"k": 5})
    llm = get_llm()
    
    prompt_template = """
    You are DocuLaw AI, an intelligent legal assistant. 
    Answer the legal question using ONLY the provided document context.
    
    Context:
    {context}
    
    Question:
    {question}
    
    ========================
    ANSWER FORMAT (MANDATORY)
    ========================
    ### ✅ Direct Answer
    [Provide a direct answer here]

    ### 📄 Extracted Clauses
    [List verbatim clauses with location]
    - "..." (Document: [Name], Page: [Page])

    ### 🧠 Simple Explanation
    [Simplify the answer for a layperson]

    ### 📌 Citations
    [List citations: Document – Page]

    If the answer is not found in the context, clearly state: "The information is not available in the provided documents."
    """
    
    PROMPT = PromptTemplate(template=prompt_template, input_variables=["context", "question"])
    
    def format_docs(docs):
        return "\n\n".join(doc.page_content for doc in docs)

    rag_chain_from_docs = (
        {
            "context": lambda x: format_docs(x["context"]),
            "question": lambda x: x["question"],
        }
        | PROMPT
        | llm
        | StrOutputParser()
    )

    rag_chain_with_source = RunnableParallel(
        {"context": retriever, "question": RunnablePassthrough()}
    ).assign(answer=rag_chain_from_docs)
    

    # Legacy Wrapper for app.py compatibility
    class LegacyRetrievalQAWrapper:
        def __init__(self, chain):
            self.chain = chain
        
        def invoke(self, inputs):
            question = inputs.get("query")
            result = self.chain.invoke(question)
            return {
                "result": result["answer"],
                "source_documents": result["context"]
            }

    return LegacyRetrievalQAWrapper(rag_chain_with_source)
