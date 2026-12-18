from pydantic import Field

from app.shared.schema import InputSchema


class ChatQuestion(InputSchema):
    question: str = Field(min_length=1, max_length=1000)


class ChatReply(InputSchema):
    answer: str = Field(min_length=1, max_length=4000)
