from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
from transformers import pipeline
from sentence_transformers import SentenceTransformer, util
from model.extract_transcript import get_transcript, get_videoid
from model.preprocess import preprocess_transcript
from model.ext_summary import generate_extractive_summary
from model.pesgasus_summary import summarize_text


import requests  # Fix the import for reqs
from flask import Flask, render_template, url_for, request as req, flash, session, redirect
import hashlib
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sumy.parsers.plaintext import PlaintextParser
from sumy.nlp.tokenizers import Tokenizer
from sumy.summarizers.lsa import LsaSummarizer  # Extractive Summarizer
from sumy.utils import get_stop_words

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})


app.secret_key = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False, unique=True)
    email = db.Column(db.String(150), nullable=False, unique=True)
    password = db.Column(db.String(150), nullable=False)

# Hashing function
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# Add your Hugging Face API Key here
HUGGING_FACE_API_KEY = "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"

# Load the Hugging Face fact-checking pipeline
fact_check_pipeline = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")

# Load a pre-trained Sentence Transformer model for similarity scoring
sentence_model = SentenceTransformer('all-MiniLM-L6-v2')


@app.route('/')
def index():
    if 'user_id' not in session:
        flash('You need to log in to access this page.', 'danger')
        return redirect(url_for('login'))
    return render_template('index.html')



@app.route('/register', methods=['GET', 'POST'])
def register():
    if req.method == 'POST':
        username = req.form['username']
        email = req.form['email']
        password = req.form['password']
        hashed_password = hash_password(password)

        # Check if user exists
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
            return redirect(url_for('register'))

        # Save user to database
        new_user = User(username=username, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if req.method == 'POST':
        email = req.form['email']
        password = req.form['password']
        hashed_password = hash_password(password)

        user = User.query.filter_by(email=email, password=hashed_password).first()

        if user:
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials. Please try again.', 'danger')

    return render_template('login.html')



@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))



@app.route("/summarizecontent", methods=["GET", "POST"])
def summarizecontent():



    
    if req.method == "POST":
        if 'user_id' not in session:
            flash('You need to log in to access this page.', 'danger')
            return redirect(url_for('login'))
        data = req.form["data"]
        maxL = int(req.form["maxL"])
        print(maxL,"fghyuj")
        print(data,"fghyuj")
        minL = maxL // 4
        summary_type = req.form["summary_type"]
        print(summary_type,"fghj")

        if summary_type == "abstractive":
            # Abstractive Summarization using Hugging Face API
            def abstractive_summary(payload):
                try:
                    headers = {"Authorization": f"Bearer {HUGGING_FACE_API_KEY}"}
                    response = requests.post(  # Fixed reqs typo
                        "https://api-inference.huggingface.co/models/facebook/bart-large-cnn",
                        headers=headers,
                        json=payload
                    )
                    response.raise_for_status()
                    result = response.json()
                    if isinstance(result, list) and "summary_text" in result[0]:
                        return result[0]["summary_text"]
                    return "Error: Could not generate summary. Please try again."
                except request.exceptions.reqException as e:  # Fixed exception type
                    return f"API Error: {e}"

            summary = abstractive_summary({
                "inputs": data,
                "parameters": {"min_length": minL, "max_length": maxL},
            })

        elif summary_type == "extractive":
            # Extractive Summarization using Sumy library
            parser = PlaintextParser.from_string(data, Tokenizer("english"))
            summarizer = LsaSummarizer()
            summarizer.stop_words = get_stop_words("english")
            count=maxL/20
            print(count)

            sentences = summarizer(parser.document, sentences_count=count)
            summary = " ".join(str(sentence) for sentence in sentences)
            print(summary)

        return render_template("index.html", result=summary)

    return render_template("index.html")


@app.route('/about')
def about():
    return render_template('about.html')




@app.route('/summarize', methods=['POST'])
def summarize():
    

    try:
        # Access the video link from the JSON body of the request
        data = request.get_json()
        video_link = data.get('video_link')
        
        if not video_link:
            return jsonify({'error': 'No video link provided'}), 400

        print(video_link, "ghh")
        video_id = get_videoid(video_link)
        print(video_id, "ghh")
        transcript = get_transcript(video_id)
        print(transcript, "ghh")
        
        # Generate the extractive summary
        summary = generate_extractive_summary(transcript)
        print("Extractive Summary:", summary)
        
        # Optionally generate the abstractive summary
        abs_summary = summarize_text(summary)
        if abs_summary is not None:
            summary = abs_summary
        
        # Fact-check the summary using Hugging Face
        fact_check_results = fact_check_summary(summary)
        
        # Calculate confidence score based on sentence similarity
        confidence_scores = check_summary_confidence(summary)

        response = {
            'transcript': transcript,
            'summary': summary,
            'video_id': video_id,
            'fact_check_results': fact_check_results,  # Fact-checking results
            'confidence_scores': confidence_scores   # Similarity-based confidence scores
        }
        
        print(response, "Response")
        return jsonify(response)

    except Exception as e:
        return jsonify({
            'transcript': "Error: Transcript not available for this video.",
            'summary': "Error: Transcript not available for this video.",
            'video_id': "No transcript available",
            'error': str(e)
        })

@app.route('/download_extension')
def download_extension():
    extension_filename = 'static/extension/chrome_extension.rar'
    return send_file(extension_filename, as_attachment=True)


@app.route('/receive_id', methods=['POST'])
def get_summary():
    try:
        data = request.json
        video_id = data['video_id']
        transcript = get_transcript(video_id)
        
        # Generate the extractive summary
        summary = generate_extractive_summary(transcript)
        
        # Optionally generate the abstractive summary
        abs_summary = summarize_text(summary)
        if abs_summary is not None:
            summary = abs_summary
        
        # Fact-check the summary using Hugging Face
        fact_check_results = fact_check_summary(summary)
        
        # Calculate confidence score based on sentence similarity
        confidence_scores = check_summary_confidence(summary)

        return jsonify({'transcript': transcript, 'summary': summary, 'fact_check_results': fact_check_results, 'confidence_scores': confidence_scores})

    except Exception as e:
        return jsonify({'transcript': "Error: Transcript not available for this video.", 'summary': "Error: Transcript not available for this video."})


# Function to perform fact-checking
def fact_check_summary(summary):
    labels = ["true", "false", "partly true"]
    fact_check_results = []
    
    # Split the summary into sentences and check each one
    sentences = summary.split('. ')
    for sentence in sentences:
        result = fact_check_pipeline(sentence, candidate_labels=labels)
        fact_check_results.append({
            "sentence": sentence,
            "fact_check": result
        })
    
    return fact_check_results


# Function to calculate confidence score using Sentence Transformers
def check_summary_confidence(summary):
    # Example corpus of verified facts (this could be a database of facts or articles)
    verified_facts = [
        "The Eiffel Tower is in Paris.",
        "The Earth revolves around the Sun.",
        "Python is a programming language."
    ]
    
    # Convert the summary and verified facts into embeddings
    summary_embeddings = sentence_model.encode(summary, convert_to_tensor=True)
    fact_embeddings = sentence_model.encode(verified_facts, convert_to_tensor=True)

    # Calculate similarity scores
    similarities = util.pytorch_cos_sim(summary_embeddings, fact_embeddings)
    
    # Extract the similarity scores
    confidence_scores = similarities[0].tolist()
    return confidence_scores


if __name__ == '__main__':
    app.debug = True
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=8000)
