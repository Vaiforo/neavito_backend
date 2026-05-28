from fastapi import APIRouter

from app.api.v1.endpoints import auth, categories, chats, favorites, health, listings, me, uploads, users

api_router = APIRouter()
api_router.include_router(health.router, tags=['health'])
api_router.include_router(auth.router, prefix='/auth', tags=['auth'])
api_router.include_router(me.router, tags=['me'])
api_router.include_router(categories.router, prefix='/categories', tags=['categories'])
api_router.include_router(listings.router, prefix='/listings', tags=['listings'])
api_router.include_router(favorites.router, prefix='/favorites', tags=['favorites'])
api_router.include_router(users.router, prefix='/users', tags=['users'])
api_router.include_router(chats.router, prefix='/chats', tags=['chats'])
api_router.include_router(uploads.router, prefix='/uploads', tags=['uploads'])
