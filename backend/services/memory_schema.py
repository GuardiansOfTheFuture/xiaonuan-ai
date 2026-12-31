from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Slot = Literal["称呼", "回复偏好", "语言偏好", "饮食偏好", "饮品偏好", "兴趣爱好",
               "音乐偏好", "阅读偏好", "运动偏好", "研究方向", "长期目标", "学习习惯", "作息习惯"]


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key: Slot
    value: str = Field(min_length=1, max_length=100)
    quote: str = Field(min_length=2, max_length=180)
    confidence: float = Field(ge=0, le=1, strict=True)


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Candidate] = Field(max_length=3)
