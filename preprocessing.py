# preprocessing.py

import os
from text_extraction import extract_text_from_file
# from pii_removal import remove_pii_from_text
from storage_utils import store_texts_in_json
import json
from docx import Document

def split_docx_by_madda(docx_path, output_json):
    """
    Reads an Arabic DOCX file, splits it by occurrences of the word 'المادة',
    and saves each resulting segment into a JSON file as a separate entry.
    Also runs PII removal on each segment if needed.
    """
    if not os.path.exists(docx_path):
        print(f"File not found: {docx_path}")
        return

    doc = Document(docx_path)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

    articles = []
    current_article = ""  # accumulate text for the current "المادة"

    for para in paragraphs:
        # Detect a new "المادة" heading:
        # Adjust this condition if your document is formatted differently.
        if para.startswith("المادة"):
            # If we already have text accumulated, push it to the list
            if current_article.strip():
                articles.append(current_article.strip())
            # start a new article
            current_article = para
        else:
            # continue accumulating
            current_article += "\n" + para

    # Catch any leftover text
    if current_article.strip():
        articles.append(current_article.strip())

    data_dict = {}
    for i, article_text in enumerate(articles, start=1):
        # cleaned_text = remove_pii_from_text(article_text)
        data_dict[f"article_{i}"] = article_text

    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(data_dict, f, ensure_ascii=False, indent=2)

    print(f"Successfully split '{docx_path}' into {len(articles)} articles.")
    print(f"Saved to: {output_json}")

def preprocess_and_store_rules(rules_folder, output_json):
    """
    Preprocess all files in rules_folder (PDF, DOCX), remove PII, then store in JSON.
    """
    data_to_store = {}
    for file_name in os.listdir(rules_folder):
        file_path = os.path.join(rules_folder, file_name)
        if os.path.isfile(file_path):
            extracted_text = extract_text_from_file(file_path)
            if extracted_text:
                # cleaned_text = remove_pii_from_text(extracted_text)
                data_to_store[file_name] = extracted_text
    # store in JSON
    store_texts_in_json(data_to_store, output_json)

def preprocess_and_store_category_docs(category_folder, output_json):
    """
    Similar to the rules folder, but this is per category (like 'admin', 'requests', etc.).
    """
    data_to_store = {}
    for file_name in os.listdir(category_folder):
        file_path = os.path.join(category_folder, file_name)
        if os.path.isfile(file_path):
            extracted_text = extract_text_from_file(file_path)
            if extracted_text:
                # cleaned_text = remove_pii_from_text(extracted_text)
                data_to_store[file_name] = extracted_text
    # store in JSON
    store_texts_in_json(data_to_store, output_json)


if __name__ == "__main__":
    # Example usage:
    
    # # 1) Preprocess Rules
    # rules_folder = "data/rules"
    # rules_output_json = "data/processed/rules.json"
    # preprocess_and_store_rules(rules_folder, rules_output_json)
    
    # # 2) Preprocess each Category
    # categories_folder = "data/categories"
    # processed_folder = "data/processed"
    
    # for category_name in os.listdir(categories_folder):
    #     cat_path = os.path.join(categories_folder, category_name)
    #     if os.path.isdir(cat_path):
    #         output_json = os.path.join(processed_folder, f"{category_name}.json")
    #         preprocess_and_store_category_docs(cat_path, output_json)
    
    # print("Preprocessing done!")

    # Suppose you store your raw DOCX in data/rules/
    rules_docx_path = "data/rules/rules.docx"
    rules_output_json = "data/processed/rules.json"

    # 1) Split the rules DOCX by "المادة" -> articles in JSON
    split_docx_by_madda(rules_docx_path, rules_output_json)

    # 2) You can then do any other preprocessing if needed,
    #    or read that JSON in your main flow.
    print("Done splitting rules!")