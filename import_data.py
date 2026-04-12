import pandas as pd
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from countries.models import CountryCurrency


def clean_cell(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


# Load Excel file
df = pd.read_excel("all_countries_and_currencies.xlsx")

for _, row in df.iterrows():
    country = clean_cell(row["Country / Territory"])
    if not country:
        continue

    CountryCurrency.objects.update_or_create(
        country=country,
        defaults={
            'currency_code': clean_cell(row["ISO 4217 Code"]),
            'currency_name': clean_cell(row["Currency Name"]),
        }
    )

print("Data imported successfully!")
