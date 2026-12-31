"""The single list of spending categories. The model, API, agent and UI all use it."""

FOOD = "Food & Dining"
GROCERIES = "Groceries"
TRAVEL = "Travel"
BILLS = "Bills & Utilities"
SHOPPING = "Shopping"
HEALTH = "Health"
ENTERTAINMENT = "Entertainment"
EDUCATION = "Education"
INVESTMENTS = "Investments"
TRANSFERS = "Transfers"

# Classes the model learns, in a fixed order.
MODEL_CATEGORIES = [
    FOOD, GROCERIES, TRAVEL, BILLS, SHOPPING, HEALTH,
    ENTERTAINMENT, EDUCATION, INVESTMENTS, TRANSFERS,
]

# Assigned by rules or by the user, never by the model.
CASH = "Cash"
OTHER = "Other"
INCOME = "Income"

SPEND_CATEGORIES = [*MODEL_CATEGORIES, CASH, OTHER]
ALL_CATEGORIES = [*SPEND_CATEGORIES, INCOME]

# Moving money between people or into investments is not consumption.
NON_CONSUMPTION = {INVESTMENTS, TRANSFERS}
