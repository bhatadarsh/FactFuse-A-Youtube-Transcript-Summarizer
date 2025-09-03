import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize, sent_tokenize
import re

nltk.download('stopwords', quiet=True)
nltk.download('punkt', quiet=True)

def generate_extractive_summary(text):
    stop_words = set(stopwords.words('english'))
    text = text.lower()  # Convert to lowercase to standardize
    print(text)
    
    # Tokenize the words
    words = word_tokenize(text)
    print("Tokenized words:", words)
    
    # Remove stopwords and unwanted tokens (e.g., 'dot' or empty strings)
    word_freq = {}
    for word in words:
        if word in stop_words or word in ['dot', '']:  # Exclude stopwords and 'dot' token
            continue
        word_freq[word] = word_freq.get(word, 0) + 1

    def add_period_after_n_words(text, n):
        words = text.split()
        result = ""
        for i, word in enumerate(words):
            result += word + " "
            if (i + 1) % n == 0 and i + 1 != len(words):
                result += ". "
        return result

    # Ensure periods are properly placed if none exist in the text
    if '.' not in text:
        text = add_period_after_n_words(text, 10)
        print("Text after adding periods:", text)

    # Tokenize the sentences
    sentences = sent_tokenize(text)
    print("Tokenized sentences:", sentences)
    
    # Rank sentences based on word frequency
    sentence_ranking = {}
    for sentence in sentences:
        for word, freq in word_freq.items():
            if word in sentence:
                sentence_ranking[sentence] = sentence_ranking.get(sentence, 0) + freq

    # Calculate the average ranking score
    rank_sum = sum(sentence_ranking.values())
    avg = int(rank_sum / len(sentence_ranking)) if sentence_ranking else 1  # Avoid division by zero

    # Generate summary based on ranking
    summary = ''
    for sentence in sentences:
        if sentence_ranking.get(sentence, 0) > avg:
            summary += ' ' + sentence

    print("Generated Summary:", summary)
    return summary
