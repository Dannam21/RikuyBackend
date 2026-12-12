from app.infrastructure.firestore.repository import Document, Transaction


def locations_path(uid: str) -> str:
    return f"users/{uid}/private_locations/current"


async def locations_for(transaction: Transaction, uid: str) -> dict[str, Document]:
    document = await transaction.get(locations_path(uid))
    return document["homes"] if document is not None else {}


async def remove_location(transaction: Transaction, uid: str, home_id: str) -> None:
    locations = await locations_for(transaction, uid)
    if home_id in locations:
        del locations[home_id]
        if locations:
            transaction.set(locations_path(uid), {"homes": locations})
        else:
            transaction.delete(locations_path(uid))
