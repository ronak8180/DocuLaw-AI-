# Tech Stack & Architecture Report: DocuLaw AI

This report provides a visual and structural breakdown of the DocuLaw AI system, explaining the data flow from document upload to AI-generated legal insights.

---

## 🚀 1. High-Level System Flow
The system operates on a **Retrieval-Augmented Generation (RAG)** architecture. Unlike standard AI, RAG ensures the model "reads" your specific documents before answering.

### **The Two Major Phases:**
1.  **Ingestion Phase**: Preparing your documents for the AI.
2.  **Query Phase**: Asking questions and getting cited answers.

```mermaid
graph LR
    subgraph "Phase 1: Ingestion"
    A[PDF Document] --> B(Extraction)
    B --> C(Chunking)
    C --> D(Embedding)
    D --> E[(FAISS Vector DB)]
    end

    subgraph "Phase 2: RAG Pipeline"
    F[User Question] --> G(Semantic Search)
    E --> G
    G --> H(Context Injection)
    H --> I[Gemini 1.5 Flash]
    I --> J[Cited Answer]
    end
```

---

## 📂 2. Detailed Ingestion Architecture (Data Setup)
When you upload a PDF, the system performs a multi-step transformation to make the "static" text searchable by "meaning."

| Component | Technology | Purpose |
| :--- | :--- | :--- |
| **PDF Loader** | `PyPDFLoader` | Extracts raw text while preserving page numbers for citations. |
| **Text Splitter** | `RecursiveCharacter` | Breaks long legal docs into smaller, manageable "chunks" (1000 chars). |
| **Embedder** | `all-MiniLM-L6-v2` | Converts text chunks into mathematical vectors (384-dimensional). |
| **Vector Store** | `FAISS` | A high-speed index that stores vectors for instant retrieval. |

### **Logical Flow:**
1.  **PDF Extraction**: Text is pulled from each page.
2.  **Overlapping Chunks**: Chunks overlap by 200 characters so that context isn't "cut off" mid-sentence.
3.  **Vectorization**: Each chunk is passed through the **MiniLM transformer** to create a unique semantic signature.

---

## 🧠 3. Retrieval & AI Generation (The Chat)
The chat interface uses the **Modern LCEL (LangChain Expression Language)** pipeline. This is a sequence of events that happens in milliseconds.

```mermaid
sequenceDiagram
    participant User
    participant App as Flask Backend
    participant DB as FAISS Vector Store
    participant AI as Gemini 1.5 Flash

    User->>App: Submits Question
    App->>DB: Search for Top 5 relevant chunks
    DB-->>App: Returns Context (Verbatim Text)
    App->>AI: Sends Question + Context + Rules
    Note over AI: AI analyzes context only
    AI-->>App: Generates Answer with Citations
    App->>User: Displays Formatted Markdown
```

### **The AI Brain: Gemini 1.5 Flash**
- **Model**: `gemini-1.5-flash-preview`
- **Why Flash?**: It provides the perfect balance of reasoning capability (understanding law) and speed (near-instant chat).
- **Prompt Logic**: We use a "Strict Context Window" rule. The AI is forbidden from making things up; if the answer isn't in the provided text, it must say so.

---

## 🎨 4. Frontend & User Experience
The system is wrapped in a high-performance, **"Obsidian" Deep-Dark Theme**.

- **Unified Dashboard**: 2-column layout (left for files, right for chat).
- **Real-Time Indicators**: Dynamic file badges show which document is currently "Live."
- **Citations**: The UI recognizes the XML-style tags from the AI and renders them as clickable or highlighted references.

---

## 🛠️ 5. Key Technical Terms
- **RAG**: Retrieval-Augmented Generation (The system's "reading" ability).
- **Embeddings**: Turning words into numbers to calculate "meaning."
- **Semantic Search**: Searching for *concept* rather than just *keywords*.
- **LCEL**: The "Engine" that manages the flow between the Database and the AI.


