# gemini_utils.py
from openai import OpenAI
import json
import ast

# We will create and store the client in a global variable after instantiation
client = None

def configure_gemini(api_key: str):
    """
    Initialize the OpenAI (Gemini) client using the given API key.
    base_url is the endpoint for the generative language service from Google.
    """
    global client
    client = OpenAI(
        api_key=api_key,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
    )

def rank_rules_with_gemini(rules_list, goal, model_name="gemini-2.0-flash-exp"):
    """
    Ask the model to rank the rules by relevance to the user's goal.
    We'll pass everything via a chat completion.
    """
    if not client:
        raise ValueError("Gemini client not configured. Call configure_gemini(api_key) first.")

    # Construct a textual list of the rules
    joined_rules = "\n".join(
        [f"{i+1}. {rule_text}" for i, rule_text in enumerate(rules_list)]
    )
    system_message = "You are a helpful assistant that ranks items by relevance."
    user_content = f"""أنت مساعد ذكي. لدينا مجموعة من اللوائح الرسمية وأريد ترتيبها حسب الصلة بالغرض التالي:
الغرض: {goal}

هذه هي اللوائح:
{joined_rules}

رجاء قم بإعادة ترتيبها حسب مدى الصلة بالغرض المقصود، وضع الترتيب النهائي هكذا:
1) [النص الأكثر صلة]
2) ...
اعرض الخمسة الأوائل فقط. قم بعرض نصوص المواد كما هي. قم بعرضها مباشرة بدون أي مقدمات أو تعليقات.
"""

    messages = [
        {"role": "system", "content": system_message},
        {"role": "user",   "content": user_content}
    ]

    response = client.chat.completions.create(
        model=model_name,
        n=1,
        messages=messages
    )
    ranked_text = response.choices[0].message.content
    return ranked_text

def generate_official_statement(
    category_examples,
    chosen_rules,
    goal,
    date_str,           
    sender,             
    recipient,          
    institution_name,   
    model_name="gemini-2.0-flash-exp"
):
    """
    Given category examples, chosen rules, user goal, and additional fields 
    (date, sender, recipient, institution), ask the model to generate an Arabic statement.
    """
    if not client:
        raise ValueError("Gemini client not configured. Call configure_gemini(api_key) first.")

    # Merge example texts
    example_texts_str = "\n---\n".join(category_examples)
    rules_str = "\n".join([f"- {r}" for r in chosen_rules]) if chosen_rules else ""

    system_message = "You are a helpful assistant specialized in writing formal Arabic letters."
    
    user_content = f"""
التاريخ: {date_str}
المرسِل: {sender}
المستقبِل: {recipient}
الجهة أو الجامعة: {institution_name}

لدينا أمثلة سابقة من هذه الفئة (حوالي {len(category_examples)} خطابات):
---
{example_texts_str}
---
قم بتجاهل اي ذكر ل[PII] وحاول استخلاص طريقة الكتابة فقط.

الغرض من هذا الخطاب: {goal}

القواعد المختارة من اللوائح (إن وجدت)):
{rules_str}

أرجو أن تنتج الآن خطابًا رسميًا باللغة العربية بنفس الأسلوب،
وأن يتضمن النقاط أو النصوص الضرورية المشار إليها في القواعد المختارة تمامًا كما هو موضح في الأمثلة وأن تكون في المقدمة واذكر رقم القواعد بدون ذكر تفاصيلها.
إذا لم تكن هناك قواعد مختارة في الأعلى قم ببدء الخطاب مباشرة بموضوعه ولا تذكر أي استناد أو إشارة إلى أية قواعد.
عند إدراج معلومات شخصية (مثل الأسماء أو الأرقام)، استبدلها بصيغة [Something].
لا تكتب مقدمات مثل "هنا هو الخطاب" أو ما شابه. أريد النص النهائي مباشرة.
"""

    messages = [
        {"role": "system", "content": system_message},
        {"role": "user",   "content": user_content}
    ]

    response = client.chat.completions.create(
        model=model_name,
        n=1,
        messages=messages
    )
    official_text = response.choices[0].message.content
    return official_text

def split_rules_with_gemini(full_text: str, model_name="gemini-2.0-flash-exp"):
    """
    Uses the Gemini model to split the given rules text into a Python list of 'مادة' elements.
    
    Parameters:
    - full_text (str): The complete text extracted from the rules document.
    - model_name (str): The name of the Gemini model to use.
    
    Returns:
    - List[str]: A list where each element is a 'مادة' text.
    """
    if not client:
        raise ValueError("Gemini client not configured. Call configure_gemini(api_key) first.")
    
    system_message = "You are a helpful assistant specialized in processing legal documents written in Arabic."

    user_content = f"""
    قم بتقسيم المواد التالي إلى مواد منفصلة. كل مادة تبدأ بـ "المادة" وتتضمن التفاصيل الخاصة بها.
    تجاهل أي مقدمة قبل أول مادة.
    استخدم المواد المعطاة فقط. 
    أعطني قائمة ببايثون حيث كل عنصر هو نص كامل لمادة واحدة. تأكد من أن تكون النتيجة قائمة بايثون صالحة يمكن استخدامها مباشرة في الكود.
    يرجى عدم إضافة أي نصوص أخرى خارج القائمة.

    النص:
    {full_text}
    """

    messages = [
        {"role": "system", "content": system_message},
        {"role": "user", "content": user_content}
    ]

    try:
        response = client.chat.completions.create(
            model=model_name,
            n=1,
            messages=messages
        )
        ranked_text = response.choices[0].message.content.strip()

        # Debug: Print the raw response from Gemini
        print(f"[Gemini] Raw response:\n{ranked_text}\n")

        # Attempt to parse the response as a Python list using ast.literal_eval
        try:
            # Ensure the response starts with '[' and ends with ']'
            start_index = ranked_text.find('[')
            end_index = ranked_text.rfind(']')
            if start_index == -1 or end_index == -1:
                raise ValueError("Response does not contain a valid Python list.")
            
            list_str = ranked_text[start_index:end_index+1]
            articles = ast.literal_eval(list_str)
            
            if isinstance(articles, list):
                print(f"[Gemini] Successfully parsed {len(articles)} articles.")
                return articles
            else:
                print("[Gemini] The parsed object is not a list. Returning an empty list.")
                return []
        
        except (ValueError, SyntaxError) as e:
            print(f"[Gemini] Error parsing the response as a Python list: {e}")
            return []
    
    except Exception as e:
        print(f"[Gemini] Error during splitting: {e}")
        return []
