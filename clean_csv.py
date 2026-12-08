import csv

# Читаем твой грязный файл
input_file = 'medicines.csv'
output_file = 'medicines_clean.csv'

seen = set()
clean_rows = []
headers = []

print("Начинаю очистку базы...")

with open(input_file, mode='r', encoding='utf-8') as f:
    reader = csv.reader(f)
    for i, row in enumerate(reader):
        # Забираем заголовки
        if i == 0:
            headers = row
            clean_rows.append(row)
            continue
        
        # Пропускаем пустые строки и случайные заголовки посередине файла
        if not row or len(row) < 5 or row[0].strip().lower() == 'name':
            continue
        
        name = row[0].strip()
        forms = row[2].strip() if len(row) > 2 else ""
        
        # Создаем уникальный ключ по названию и форме выпуска (чтобы сохранить и таблетки, и гель)
        unique_key = f"{name}_{forms}".lower()
        
        if unique_key not in seen:
            seen.add(unique_key)
            
            # ИСПРАВЛЕНИЕ БАГА: Дописываем беременность Аспирину и другим НПВС
            if name.lower() in ["аспирин", "ибупрофен", "диклофенак", "нимесулид"]:
                # Проверяем, есть ли колонка incompatible (индекс 7)
                if len(row) > 7:
                    if "беремен" not in row[7].lower():
                        row[7] = row[7] + ", Беременность" if row[7] else "Беременность"
                        
            clean_rows.append(row)

# Записываем чистый файл
with open(output_file, mode='w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerows(clean_rows)

print(f"Готово! Очищено строк: {len(clean_rows)}. Новый файл: {output_file}")
