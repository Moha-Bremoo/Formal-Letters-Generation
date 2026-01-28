# pii_removal.py

# import stanza

# Initialize the Stanza pipeline for Arabic
# Use "ner" processor for named entity recognition
# nlp = stanza.Pipeline(lang="ar", processors="tokenize,ner")

# Decide which entity types to mask
PII_LABELS = {"PER", "LOC"}  # Stanza’s typical labels without prefixes (B-, I-, etc.)
"""
def remove_pii_from_text(text: str) -> str:
    doc = nlp(text)
    masked_words = []

    for sentence in doc.sentences:
        for token in sentence.tokens:
            # Extract the NER label for each token
            # Stanza provides NER labels as `token.ner`
            ner_label = token.ner.split("-")[-1]  # Get the main label without B- or I-
            if ner_label in PII_LABELS:
                masked_words.append("[PII]")
            else:
                masked_words.append(token.text)

    return " ".join(masked_words)
"""