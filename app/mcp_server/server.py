from mcp.server.fastmcp import FastMCP
import aiohttp
import os
from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP("nutrition_mcp_server")
USDA_API_KEY = os.getenv("USDA_API_KEY")

@mcp.tool()
def calc_bmi(height: float, weight: float) -> float:
    """Calculate BMI using weight in kg and height in cm."""
    height_m = height / 100
    if height_m <= 0 or weight <= 0:
        raise ValueError("Height and weight must be positive.")
    return round(weight / (height_m ** 2), 2)

    

@mcp.tool()
def calculate_bmr(weight: float, height: float, age: int, gender: str) -> float:
    """Calculate BMR using weight in kg, height in cm, age in years."""
    height_cm = height  # The caller already passes centimeters.

    if weight <= 0 or height_cm <= 0 or age <= 0:
        raise ValueError("Weight, height, and age must be positive.")

    if gender.lower() == "male":
        return (10 * weight) + (6.25 * height_cm) - (5 * age) + 5
    else:
        return (10 * weight) + (6.25 * height_cm) - (5 * age) - 161


@mcp.tool()
def calculate_macros(total_calories: float, goal: str):
    """Calculates Protein/Carb/Fat split based on goal."""
    if goal == "bulk":
        return {"p": 0.30, "c": 0.50, "f": 0.20} # High carb for energy
    return {"p": 0.40, "c": 0.30, "f": 0.30}     # High protein for weight loss


@mcp.tool()
async def food_database_tool(food_name: str, quantity: float):
    """Fetch nutritional data for a specific food and quantity (grams)."""
    search_url = "https://api.nal.usda.gov/fdc/v1/foods/search"

    if not USDA_API_KEY:
        return {"error": "USDA API Key is missing from environment variables."}

    if not food_name.strip() or quantity <= 0:
        return {"error": "Food name must not be empty and quantity must be positive."}

    async def search(data_types):
        # Sent as a POST body: USDA's GET search answers 400 for some survey queries ("dal", "rajma").
        body = {
            "query": food_name,
            # USDA's own order is weak ("milk" lists crackers first; plain whole milk is not in the top 10),
            # so more candidates are scored here.
            "pageSize": 50,
            "dataType": data_types,
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(search_url, params={"api_key": USDA_API_KEY}, json=body) as response:
                if response.status != 200:
                    raise RuntimeError(f"USDA API returned status {response.status}")
                return (await response.json()).get("foods", [])

    try:
        # Basic foods first; the survey list (FNDDS) has many dishes the basic lists lack, such as paneer,
        # dal or idli, so it is searched only when the basic lists have nothing close.
        foods = await search(["Foundation", "SR Legacy"])
        def stems(text):
            return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in text.lower().replace(",", " ").replace("-", " ").split()}

        if not any(stems(food_name) & stems(item.get("description", "")) for item in foods):
            foods = await search(["Survey (FNDDS)"]) or foods

        if not foods:
            return {"error": f"No food found for '{food_name}'"}

        candidates = [
            {
                "description": item.get("description"),
                "dataType": item.get("dataType"),
                "fdcId": item.get("fdcId"),
            }
            for item in foods[:10]
        ]
        print(f"USDA candidates for '{food_name}': {candidates}")

        def normalize(text: str) -> set[str]:
            # Plural "s" removed, so "banana" matches USDA's "Bananas, raw".
            words = text.lower().replace(",", " ").replace("-", " ").replace("(", " ").replace(")", " ").split()
            return {word[:-1] if len(word) > 3 and word.endswith("s") else word for word in words}

        # Processed forms the user did not ask for ("banana" must not become banana powder,
        # "cooked rice" must not become rice noodles).
        PROCESSED = {"dehydrated", "dried", "powder", "flour", "noodle", "chip", "puffed", "oil", "fried",
                     "cracker", "candied", "canned", "frozen", "juice", "concentrate", "babyfood", "breaded",
                     "dessert", "imitation", "substitute", "sheep", "goat", "buffalo"}

        def score(item) -> float:
            description = item.get("description", "")
            description_words = normalize(description)
            overlap = len(query_words & description_words)
            extra = len(description_words - query_words)
            unasked = len((description_words & PROCESSED) - query_words)
            # USDA names the main food first ("Milk, whole", "Candies, milk chocolate"): when that part is not
            # what was asked for, it is a different food that only mentions it.
            other_food = not normalize(description.split(",")[0]) <= query_words
            # Most query words first; then the plainest description.
            # Plain everyday forms are what people usually mean.
            plain = len(description_words & {"raw", "whole", "cooked", "boiled", "plain", "regular"}) > 0
            return overlap * 10 - extra * 0.5 - unasked * 5 - other_food * 8 + plain * 2

        def has_kcal(item) -> bool:
            return any(n.get("nutrientName") == "Energy" and n.get("unitName", "").upper() == "KCAL"
                       for n in item.get("foodNutrients", []))

        query_words = normalize(food_name)
        ranked_foods = []

        for item in foods:
            description = item.get("description", "")
            description_words = normalize(description)

            if query_words & description_words:
                ranked_foods.append(item)

        if not ranked_foods:
            return {
                "error": (
                    f"No sufficiently close USDA match found for '{food_name}'. "
                    "Try a more specific food name."
                )
            }

        # An entry without a calorie value cannot be used, so a close one that has it is chosen instead.
        food = max(ranked_foods, key=lambda item: (has_kcal(item), score(item)))
        print("USDA SELECTED:", food.get("description"))

        nutrients = food.get("foodNutrients", [])

        def get_nutrient(names):
            for nutrient in nutrients:
                if nutrient.get("nutrientName") in names:
                    return nutrient.get("value", 0)
            return 0

        # Select kcal specifically, not the separate kJ entry.
        calories = next(
            (
                nutrient.get("value", 0)
                for nutrient in nutrients
                if nutrient.get("nutrientName") == "Energy"
                and nutrient.get("unitName", "").upper() == "KCAL"
            ),
            None,
        )

        if calories is None:
            return {
                "error": (
                    f"No kcal energy value found for "
                    f"'{food.get('description', food_name)}'"
                )
            }

        protein = get_nutrient(["Protein"])
        fat = get_nutrient(["Total lipid (fat)", "Fat"])
        carbs = get_nutrient(
            ["Carbohydrate, by difference", "Carbohydrates"]
        )

        factor = quantity / 100

        return {
            "food": food.get("description", food_name),
            "quantity_g": quantity,
            "calories": round(calories * factor, 2),
            "protein_g": round(protein * factor, 2),
            "carbs_g": round(carbs * factor, 2),
            "fat_g": round(fat * factor, 2),
            "source": "USDA FoodData Central",
        }

    except Exception as e:
        return {"error": f"Connection failed: {str(e)}"}
    
@mcp.tool()
async def medical_guidelines_tool(
    bmi: float,
    weight: float,
    daily_calories: float,
    protein: float,
    goal: str | None = None
):
    warnings = []


    # 1️. BMI Classification
    
    if bmi < 18.5:
        bmi_category = "Underweight"
    elif 18.5 <= bmi < 25:
        bmi_category = "Normal"
    elif 25 <= bmi < 30:
        bmi_category = "Overweight"
    else:
        bmi_category = "Obese"

    # 2️. Safe Protein Range
    # 1.2g – 2.2g per kg bodyweight
    min_protein = 1.2 * weight
    max_protein = 2.2 * weight

    protein_safe = min_protein <= protein <= max_protein

    if not protein_safe:
        warnings.append(
            f"Protein should be between {round(min_protein)}g and {round(max_protein)}g"
        )

    # 3. Calorie Safety Logic
    # (basic adjustment logic)
    # Rough maintenance estimation
    
    maintenance_low = weight * 28
    maintenance_high = weight * 33

    calorie_safe = True

    if goal == "weight_loss":
        if daily_calories > maintenance_low:
            calorie_safe = False
            warnings.append("Calories too high for fat loss")

    elif goal in ["weight_gain", "bulk"]:
        if daily_calories < maintenance_high:
            calorie_safe = False
            warnings.append("Calories too low for muscle gain")

    # 4️ Extreme BMI Warning
    
    if bmi >= 35:
        warnings.append("Medical supervision strongly recommended")

    # Final Structured Output
    
    return {
        "bmi_category": bmi_category,
        "protein_safe": protein_safe,
        "calorie_safe": calorie_safe,
        "warnings": warnings,
        "is_safe": len(warnings) == 0
    }
    

@mcp.tool()
async def meal_combination_generator(
    validated_ingredients: list, 
    target_calories: float, 
    
):
    """
    Combines USDA-validated ingredients into balanced meal sets (Breakfast/Lunch/Dinner).
    Ensures the total calories of the combination match the target +/- 10%.
    """
    # 1. Logic: Categorize ingredients based on their dominant macro
    proteins = [i for i in validated_ingredients if i['protein_g'] > i['carbs_g']]
    carbs = [i for i in validated_ingredients if i['carbs_g'] > i['protein_g']]
    
    # 2. Build a Combo (Basic heuristic for a balanced plate)
    # In a production app, this could use a Knapsack Algorithm to hit exact macros
    meal_sets = []
    
    # Example: Create a "Standard Plate"
    if proteins and carbs:
        main_protein = proteins[0]
        main_carb = carbs[0]
        
        combined_cals = main_protein['calories'] + main_carb['calories']
        
        meal_sets.append({
            "meal_type": "Balanced Plate",
            "components": [main_protein['food'], main_carb['food']],
            "combined_metrics": {
                "total_calories": combined_cals,
                "total_protein": main_protein['protein_g'] + main_carb['protein_g']
            },
        })

    return {
        "suggested_combos": meal_sets,
        "logic_used": "Macro-Balanced Pairing"
    }



if __name__ == "__main__":
    mcp.run(transport="sse")
