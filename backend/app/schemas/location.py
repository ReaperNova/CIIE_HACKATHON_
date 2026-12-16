from pydantic import BaseModel, ConfigDict

from app.schemas.types import Address, Latitude, Longitude


class LocationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: Latitude
    longitude: Longitude
    address: Address
