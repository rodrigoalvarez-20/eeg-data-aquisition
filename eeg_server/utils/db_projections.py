from bson import ObjectId


def get_experiment_info_for_user(id_experiment: str):
    return [
        {"$match": {"_id": ObjectId(id_experiment)}},
        {"$unwind": {"path": "$items"}},
        {
            "$project": {
                "_id": "$_id",
                "name": "$name",
                "characteristics": "$characteristics",
                "item": {"$toObjectId": "$items"},
            }
        },
        {
            "$lookup": {
                "from": "data_items",
                "localField": "item",
                "foreignField": "_id",
                "as": "info",
            }
        },
        {"$unwind": {"path": "$info"}},
        {
            "$set": {
                "item_id": {"$toString": "$info._id"},
                "label": "$info.label",
                "difficulty": "$info.difficulty_level",
                "lang": "$info.language",
                "img_url": "$info.image_url",
            }
        },
        {"$unset": ["item", "info"]},
    ]
