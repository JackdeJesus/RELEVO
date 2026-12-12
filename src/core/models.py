from datetime import date, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, WithJsonSchema, model_validator

from pydantic_core import PydanticCustomError

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Request(Model):
    owner: Text = Field(max_length=100)
    delegate: Text = Field(max_length=100)
    start: date
    end: date
    description: Text = Field(max_length=6000)

    @model_validator(mode="after")
    def validate_period(self):
        if self.start > self.end:
            raise ValueError("La fecha de regreso debe ser igual o posterior a la de inicio.")
        if self.end == date.max:
            raise ValueError("Elige una fecha de fin anterior al año 9999.")
        return self


class Responsibility(Model):
    title: Text
    instructions: Text
    priority: Literal["Alta", "Media", "Baja"]


class Inventory(Model):
    responsibilities: list[Responsibility]
    pending: list[Text]


LocalTime = Annotated[time, WithJsonSchema({"type": "string", "description": "Hora local HH:MM:SS sin zona horaria"})]


class Activity(Responsibility):
    day: date | None
    starts: LocalTime | None = Field(description="Hora local de inicio. Usa null si se desconoce.")
    ends: LocalTime | None = Field(description="Hora local de fin, estrictamente posterior al inicio en el mismo día. Usa null si falta el inicio o el fin.")
    dependencies: list[Text]

    @model_validator(mode="after")
    def validate_hours(self):
        for value in (self.starts, self.ends):
            if value and (value.tzinfo or value.microsecond):
                raise PydanticCustomError("local_time_required", "Usa horas locales sin zona ni fracciones.")
        if self.ends and (self.starts is None or self.ends <= self.starts):
            raise PydanticCustomError("invalid_time_range", "La hora final debe ser posterior a la inicial.")
        return self


class Schedule(Model):
    activities: list[Activity]
    pending: list[Text]


class Review(Model):
    warnings: list[Text]
    pending: list[Text]


class Package(Model):
    summary: Text
    responsibilities: list[Responsibility]
    activities: list[Activity]
    warnings: list[Text]
    pending: list[Text]
