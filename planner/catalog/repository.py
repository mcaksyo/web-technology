from decimal import Decimal

from bson import ObjectId
from bson.decimal128 import Decimal128
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from .schemas import Game, GameInput


class GameRepository:
    def __init__(self, database: AsyncIOMotorDatabase) -> None:
        self.collection = database.get_collection("games")

    @staticmethod
    def _fields(game: GameInput) -> dict:
        fields = game.model_dump()
        fields["rental_price"] = Decimal128(game.rental_price.quantize(Decimal("0.01")))
        return fields

    @staticmethod
    def _from_document(document: dict) -> Game:
        return Game.model_validate({
            **document,
            "id": str(document["_id"]),
            "rental_price": document["rental_price"].to_decimal(),
        })

    async def list(self) -> list[Game]:
        return [
            self._from_document(document)
            async for document in self.collection.find().sort("_id", -1)
        ]

    async def get(self, game_id: ObjectId) -> Game | None:
        document = await self.collection.find_one({"_id": game_id})
        return self._from_document(document) if document is not None else None

    async def create(self, game: GameInput) -> Game:
        document = {**self._fields(game), "status": "active"}
        result = await self.collection.insert_one(document)
        return self._from_document({**document, "_id": result.inserted_id})

    async def update(self, game_id: ObjectId, game: GameInput) -> Game | None:
        document = await self.collection.find_one_and_update(
            {"_id": game_id},
            {"$set": self._fields(game)},
            return_document=ReturnDocument.AFTER,
        )
        return self._from_document(document) if document is not None else None
