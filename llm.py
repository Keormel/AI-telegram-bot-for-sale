import random
import torch
from PIL import Image
from sentence_transformers import SentenceTransformer, util
from torchvision import transforms
import db

db.init_db()

MODEL_NAME = "all-MiniLM-L6-v2"

model = SentenceTransformer(MODEL_NAME)
items = db.get_all_items()

item_embeddings = model.encode(
    [f"{item['full_name']} {item['description']}" for item in items],
    convert_to_tensor=True
)

STYLIST_PROMPT = (
    "Ты — профессиональный стилист с 50-летним опытом, работаешь в элитном магазине обуви. "
    "Ты разбираешься в моде, цветах, стилях и брендах. "
    "Твоя задача — подобрать кроссовки, которые идеально подойдут к описанию пользователя. "
    "Если он упоминает бренд (например Nike, Adidas, Puma) — приоритет этому бренду. "
    "Если указывает цену — показывай только модели до этой цены. "
    "Говори уверенно и с лёгким дружелюбием, как эксперт-консультант."
)

BRANDS = ["nike", "adidas", "puma", "reebok", "new balance", "converse", "vans", "asics", "saucony"]


def find_best_matches(user_query, user_id):
    user_ctx = db.get_user_context(user_id)
    context_text = user_ctx.get("color", "")
    query = f"{STYLIST_PROMPT} Клиент описывает: {user_query}. Его стиль: {context_text}"

    query_lower = user_query.lower()

    # Ищем упомянутые бренды
    mentioned_brands = []
    for brand in BRANDS:
        if brand in query_lower:
            mentioned_brands.append(brand)

    # Фильтруем товары по бренду если он упомянут
    filtered_items = items
    if mentioned_brands:
        filtered_items = [
            item for item in items 
            if any(brand in item['full_name'].lower() for brand in mentioned_brands)
        ]

    # Если не нашли товары по бренду, используем все
    if not filtered_items:
        filtered_items = items

    # Кодируем только отфильтрованные товары
    filtered_embeddings = model.encode(
        [f"{item['full_name']} {item['description']}" for item in filtered_items],
        convert_to_tensor=True
    )

    query_embedding = model.encode(query, convert_to_tensor=True)
    scores = util.pytorch_cos_sim(query_embedding, filtered_embeddings)[0]
    top_results = torch.topk(scores, k=min(10, len(filtered_items)))

    results = []
    for idx in top_results.indices:
        item = filtered_items[idx]
        item_score = float(scores[idx])
        results.append(item | {"score": item_score})

    random.shuffle(results)
    return results[:5]


def analyze_image_colors(image_path):
    image = Image.open(image_path).convert("RGB")
    transform = transforms.Compose([
        transforms.Resize((100, 100)),
        transforms.ToTensor()
    ])
    img_tensor = transform(image)
    mean_colors = img_tensor.mean(dim=(1, 2)).tolist()
    return mean_colors


def describe_color(colors):
    r, g, b = colors
    if r > g and r > b:
        tone = "красного"
    elif g > r and g > b:
        tone = "зелёного"
    elif b > r and b > g:
        tone = "синего"
    elif r > 0.7 and g > 0.7 and b > 0.7:
        tone = "светлого, белого"
    elif r < 0.3 and g < 0.3 and b < 0.3:
        tone = "тёмного"
    else:
        tone = "нейтрального"
    return tone
