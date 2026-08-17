PRICING = {
    "plumbing": {
        "basic_repair": 75,
        "emergency_repair": 150,
        "drain_cleaning": 100,
        "pipe_repair": 125,
    },
    "hvac": {
        "ac_service": 80,
        "ac_repair": 150,
        "ac_installation": 500,
    },
    "salon": {
        "haircut": 30,
        "hair_styling": 50,
        "braids": 100,
    },
}


def quote_job(category: str, service: str) -> dict:
    """Return a service quote from the business pricing matrix."""

    category = category.lower().strip()
    service = service.lower().strip().replace(" ", "_")

    category_prices = PRICING.get(category)

    if not category_prices:
        return {
            "success": False,
            "message": f"No pricing category found for '{category}'.",
        }

    price = category_prices.get(service)

    if price is None:
        return {
            "success": False,
            "message": f"No price found for '{service}'.",
        }

    return {
        "success": True,
        "category": category,
        "service": service,
        "price": price,
        "currency": "USD",
    }