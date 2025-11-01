import os

base_dirs = ["db", "ui"]
old_term = "income_type"
new_term = "category"

for base in base_dirs:
    for root, dirs, files in os.walk(base):
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                if old_term in content:
                    new_content = content.replace(old_term, new_term)
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write(new_content)
                    print(f"✅ Updated {file_path}")
