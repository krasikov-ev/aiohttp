
import json

from schema import validate, CreateAdvertisementRequest, UpdateAdvertisementRequest
from aiohttp import web
from aiohttp.web import Application, Request, json_response, run_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession as SessType

from models import AsyncSession, Advertisement, close_orm, init_orm


def get_error(error_cls, message):
    err_message = {"error": message}
    err_json = json.dumps(err_message)
    return error_cls(
        text=err_json,
        content_type="application/json",
    )


async def orm_context(app: web.Application):
    # print("START")
    await init_orm()
    yield
    await close_orm()
    # print("FINISH")


@web.middleware
async def session_middleware(request: web.Request, handler):
    # перед каждой вью
    async with AsyncSession() as session:
        request.session = session
        response = await handler(request)
        # после каждой вью
        return response


app = Application()
app.cleanup_ctx.append(orm_context)
app.middlewares.append(session_middleware)


async def add_adv(session: SessType, adv: Advertisement):
    session.add(adv)
    try:
        await session.commit()
    except IntegrityError:
        raise web.HTTPConflict(
            text='{"error": "advertisement with this title already exists"}',
            content_type="application/json",
        )


class AdvertisementView(web.View):

    @property
    def adv_id(self):
        return int(self.request.match_info["adv_id"])

    @property
    def session(self) -> SessType:
        return self.request.session

    async def get_current_adv(self):
        adv = await self.session.get(Advertisement, self.adv_id)
        if adv is None:
            raise get_error(web.HTTPNotFound, "Advertisement not found")
        return adv

    async def get(self):
        adv = await self.get_current_adv()
        return web.json_response(adv.dict)

    async def post(self):
        # json_data = await self.request.json()
        # adv = Advertisement(
        #     title=json_data["title"],
        #     description=json_data["description"],           
        #     owner=json_data["owner"]
        # )
        json_data = await self.request.json()
        validated_data = validate(CreateAdvertisementRequest, json_data)
        adv = Advertisement(**validated_data)
        await add_adv(self.session, adv)
        return web.json_response(adv.id_dict)

    async def patch(self):
        json_data = await self.request.json()
        adv = await self.get_current_adv()
        if "title" in json_data:
            adv.title = json_data["title"]
        if "description" in json_data:
            adv.description = json_data["description"]
        if "owner" in json_data:
            adv.owner = json_data["owner"]        
        await add_adv(self.session, adv)
        return web.json_response(adv.id_dict)

    async def delete(self):
        adv = await self.get_current_adv()
        await self.session.delete(adv)
        await self.session.commit()
        return json_response({"status": "deleted"})


# async def hello_world(request: Request):
#     some_id = int(request.match_info["some_id"])
#     json_data = await request.json()
#     qs = request.query
#     headers = request.headers
#     print(f"{some_id=}")
#     print(f"{json_data=}")
#     print(f"{qs=}")
#     print(f"{headers=}")
#     http_response = json_response({"hello": "world"})
#     return http_response


app.add_routes(
    [
        # web.post(r"/hello/world/{some_id:\d+}", hello_world),
        web.get(r"/advs/{adv_id:\d+}", AdvertisementView),
        web.patch(r"/advs/{adv_id:\d+}", AdvertisementView),
        web.delete(r"/advs/{adv_id:\d+}", AdvertisementView),
        web.post(r"/advs", AdvertisementView),
    ]
)

run_app(app)
