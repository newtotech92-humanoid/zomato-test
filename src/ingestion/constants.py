"""Shared constants for dataset ingestion."""

HF_DATASET_ID = "ManikaSaini/zomato-restaurant-recommendation"
HF_SPLIT = "train"

# Cache schema version — bump when canonical columns or transforms change.
CACHE_SCHEMA_VERSION = 2

DEFAULT_CACHE_PATH = "data/restaurants.parquet"

CANONICAL_COLUMNS = [
    "id",
    "name",
    "location",
    "cuisines",
    "cost_for_two",
    "budget_band",
    "rating",
    "votes",
    "attributes",
]

# Budget bands from approx cost for two (INR).
# Inclusive upper bounds:
#   low:    cost <= LOW_MAX
#   medium: LOW_MAX < cost <= MEDIUM_MAX
#   high:   cost > MEDIUM_MAX
BUDGET_LOW_MAX = 500
BUDGET_MEDIUM_MAX = 1000

# Common cuisine aliases → normalized lowercase form.
CUISINE_ALIASES: dict[str, str] = {
    "north indian": "north indian",
    "south indian": "south indian",
    "chinese": "chinese",
    "fast food": "fast food",
    "street food": "street food",
    "multi cuisine": "multi-cuisine",
    "multicuisine": "multi-cuisine",
    "multi-cuisine": "multi-cuisine",
    "cafe": "cafe",
    "café": "cafe",
    "ice cream": "ice cream",
    "biryani": "biryani",
    "bbq": "bbq",
    "barbeque": "bbq",
    "barbecue": "bbq",
}

# This Hugging Face dump is Bangalore Zomato data; localities omit the city name.
DEFAULT_CITY = "Bangalore"
CITY_ALIASES = {
    "bangalore": "Bangalore",
    "bengaluru": "Bangalore",
    "blr": "Bangalore",
}
