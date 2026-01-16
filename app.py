from flask import Flask, render_template, request, jsonify
import os
from werkzeug.utils import secure_filename
from rag_pipeline import ingest_document, get_qa_chain

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Routes
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/dashboard')
def dashboard():
    return render_template('index.html')


# Global Cache for QA Chain
_qa_chain = None

@app.route('/upload', methods=['POST'])
def upload_file():
    global _qa_chain
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    
    if file:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        try:
            num_chunks = ingest_document(filepath)
            # Invalidate the cached chain so it reloads with the new document
            _qa_chain = None
            return jsonify({"success": True, "message": f"Document processed successfully! Created {num_chunks} chunks.", "filename": filename}), 200
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

@app.route('/query', methods=['POST'])
def query():
    global _qa_chain
    data = request.get_json()
    question = data.get('question')
    if not question:
        return jsonify({"error": "No question provided"}), 400
    
    try:
        if _qa_chain is None:
            print("Initializing QA Chain (First time or after upload)...")
            _qa_chain = get_qa_chain() 
            
        result = _qa_chain.invoke({"query": question})
        
        answer = result['result']
        sources = []
        if 'source_documents' in result:
            for doc in result['source_documents']:
                sources.append({
                    "page": doc.metadata.get('page', 'N/A'),
                    "source": os.path.basename(doc.metadata.get('source', 'Unknown'))
                })
            
        return jsonify({"answer": answer, "sources": sources}), 200
    except Exception as e:
        error_msg = str(e)
        if "RESOURCE_EXHAUSTED" in error_msg:
            error_msg = "Gemini API quota exceeded. Please wait a few seconds and try again, or check your API usage limits."
        print(f"Error: {e}")
        return jsonify({"error": error_msg}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
