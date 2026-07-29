from database import add_card_to_collection, get_card_by_id
import sys

if len(sys.argv) < 3:
    print("Использование: python add_card.py <user_id> <card_id> [quantity]")
    print("Пример: python add_card.py 123456789 gold_rock 5")
    sys.exit(1)

user_id = int(sys.argv[1])
card_id = sys.argv[2]
quantity = int(sys.argv[3]) if len(sys.argv) > 3 else 1

card = get_card_by_id(card_id)
if not card:
    print(f"❌ Карта {card_id} не найдена!")
    sys.exit(1)

add_card_to_collection(user_id, card_id, quantity)
print(f"✅ Добавлено {quantity} карт {card['display_name']} игроку {user_id}")