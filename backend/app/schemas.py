"""Request bodies. Sizes are limited here so bad input is rejected before any work is done."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.categories import NON_CONSUMPTION, SPEND_CATEGORIES


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ChatRequest(Strict):
    message: str = Field(min_length=1, max_length=4000)


class MessagesRequest(Strict):
    text: str = Field(min_length=1, max_length=50_000)


class CategoryUpdate(Strict):
    category: str

    @field_validator("category")
    @classmethod
    def known(cls, value: str) -> str:
        if value not in SPEND_CATEGORIES:
            raise ValueError("Unknown category")
        return value


class BudgetUpdate(CategoryUpdate):
    limit: float | None = Field(default=None, gt=0, le=1e8, allow_inf_nan=False)

    @field_validator("category")
    @classmethod
    def budgetable(cls, value: str) -> str:
        if value in NON_CONSUMPTION:
            raise ValueError("Investments and transfers do not have spending limits")
        return value
