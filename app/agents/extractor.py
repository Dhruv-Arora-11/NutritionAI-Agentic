import os
import asyncio
from typing import Optional, Dict, Any, List, Literal, Union
from pydantic import BaseModel
from dotenv import load_dotenv
from groq import Groq
import json

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# 1. Update the Schema to include ALL fields the LLM might return
class ExtractionSchema(BaseModel):
    user_name: Optional[str] = None
    intent: Optional[Literal["plan_new_diet", "log_food", "general_query"]] = None
    goal: Optional[str] = None
    height: Optional[float] = None
    weight: Optional[float] = None
    age: Optional[int] = None
    gender: Optional[Literal["male", "female"]] = None
    diet_preference: Optional[str] = None
    # One food ({"name", "quantity"}) or several when the user lists more than one.
    logged_food: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]] = None

async def extractor_node(state: dict):
    user_input = state.get("user_input", "")
    system_prompt = """
    You are a Precise Health Data Extractor.
    Extract the following from the user input into a JSON object:
    1. "user_name": The user's name (e.g., "Amit" from "I am Amit"). If not mentioned, return null.
    2. "intent": MUST be one of:
       - "log_food": the user says what they ate or drank.
       - "plan_new_diet": the user wants a diet/meal plan or gives their body details (height, weight, goal).
       - If the message only gives personal details (name, age, gender, height, weight, goal, diet preference),
         the intent is "plan_new_diet": the user is answering the questions needed for their plan.
       - "general_query": any other nutrition or health question (e.g. "Is creatine safe?", "how much protein do I need?").
    3. "height" (in cm), "weight" (in kg), "goal", "diet_preference" ("veg", "non-veg" or "vegan"): extract values if present.
    4. "logged_food": if intent is "log_food", a list of {"name": str, "quantity": float} with quantity in GRAMS.
       Convert pieces and servings to an estimated weight in grams (e.g. 1 boiled egg = 50, 1 banana = 118,
       1 roti = 40, 1 cup cooked rice = 160, 1 glass of milk = 250).
    Use JSON null (not the text "null") for anything not mentioned.
    5. "age": Extract the user's age in years as an integer, if provided.
    6. "gender": Extract "male" or "female" if explicitly provided; otherwise return null.
    """

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ],
        max_tokens=4096,
        response_format={"type": "json_object"}
    )
    
    raw_content = response.choices[0].message.content
    
    try:
        # 1. Load as a standard dict first to clean it
        data_dict = json.loads(raw_content)
        
        """
            if there is some feild missing, then it can cause the null string issue, so fixing that as well.
            but we are already handling, if there is some missing infromation about user except intent, then it will 
            be asking user again about that info, but in case of unknown intent, we are not handling that.
        """
        
        # Models sometimes write the text "null"/"none"/"" instead of JSON null; one such field used to fail
        # validation and throw away everything else extracted (name, height, weight, intent).
        data_dict = {
            key: value
            for key, value in data_dict.items()
            if not (isinstance(value, str) and value.strip().lower() in {"", "null", "none", "unknown", "n/a"})
        }
        if isinstance(data_dict.get("gender"), str):
            gender = data_dict["gender"].strip().lower()
            data_dict["gender"] = gender if gender in {"male", "female"} else None

        valid_intents = ["plan_new_diet", "log_food", "general_query"]
        if data_dict.get("intent") not in valid_intents:
            # If it's "null", "Unknown", or None, default to plan_new_diet
            data_dict["intent"] = "plan_new_diet"

        # 3. Validate the cleaned dict with Pydantic
        data = ExtractionSchema(**data_dict)
        # Only return fields the LLM actually found. Returning None would
        # overwrite values already in the state (e.g. user_name sent by the
        # app, or height/weight from an earlier message).
        return data.model_dump(exclude_none=True)

    except Exception as e:
        print(f"--- LOG: Extraction cleaning failed: {e} ---")
        # Return a safe fallback so the Graph continues
        return {"intent": "plan_new_diet"}
    
    
if __name__ == "__main__":
    # Test 1: Planning
    print("Test 1 (Planning):")
    print(asyncio.run(extractor_node({"user_input": "I am 1.75m and 70kg, help me lose weight"})))
    
    # Test 2: Logging
    print("\nTest 2 (Logging):")
    print(asyncio.run(extractor_node({"user_input": "I just ate a 200g chicken breast"})))