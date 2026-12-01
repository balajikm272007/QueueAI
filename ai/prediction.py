from datetime import datetime

SERVICE_TIMES = {
    "General": 5,
    "Billing": 8,
    "Support": 12,
    "Consultation": 15
}

def predict_wait_time(people_ahead: int, service_type: str = "General") -> int:
    """Predicts wait time in minutes using queue depth, service type, and peak-hour load."""
    if people_ahead <= 0:
        return 0

    base_minutes = SERVICE_TIMES.get(service_type, 5)
    hour = datetime.now().hour

    # Peak traffic multiplier during busy hours (10 AM - 2 PM and 5 PM - 7 PM)
    if (10 <= hour <= 14) or (17 <= hour <= 19):
        load_multiplier = 1.25
    else:
        load_multiplier = 1.0

    estimated = round(people_ahead * base_minutes * load_multiplier)
    return max(estimated, 1)