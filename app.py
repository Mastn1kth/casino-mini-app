from __future__ import annotations

import asyncio
import json
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from auth import (
    create_token,
    generate_client_seed,
    generate_server_seed,
    verify_token,
    verify_telegram_init,
)
from config import settings
from database import (
    add_event,
    create_user,
    get_events,
    get_leaderboard,
    get_user,
    init_db,
    get_seed,
    get_last_revealed_seed,
    rotate_seed,
    increment_nonce,
    debit_balance as db_debit,
    credit_balance as db_credit,
    get_all_history,
)
from games import all_games
from games.crash import crash_game
from games.provably import ProvablyFair


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.demo_mode:
        if settings.jwt_secret.startswith("change-me-"):
            raise RuntimeError("CASINO_JWT_SECRET must be changed outside demo mode")
        if not settings.bot_token:
            raise RuntimeError("CASINO_BOT_TOKEN is required outside demo mode")
    init_db()
    task = asyncio.create_task(crash_game.run_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="Casino Mini App", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")


class TelegramAuthRequest(BaseModel):
    initData: str


class GameRequest(BaseModel):
    stake: int = Field(ge=settings.min_stake, le=settings.max_stake)
    choice: str = ""


class MinesStartRequest(BaseModel):
    stake: int = Field(ge=settings.min_stake, le=settings.max_stake)
    mines: int = Field(default=3, ge=1, le=24)


class MinesRevealRequest(BaseModel):
    cell: int = Field(ge=0, le=24)


class BlackjackStartRequest(BaseModel):
    stake: int = Field(ge=settings.min_stake, le=settings.max_stake)


class DepositRequest(BaseModel):
    amount: int = Field(default=1000, ge=50, le=1_000_000)


class SeedRotateRequest(BaseModel):
    clientSeed: str | None = Field(default=None, min_length=1, max_length=128)


@app.get("/api/health")
def health():
    return {"ok": True, "mode": "demo-no-real-money"}


def _auth(request: Request) -> str:
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    if not token:
        raise HTTPException(status_code=401, detail="No token")
    user_id = verify_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user_id


def _get_or_create_user(user_id: str) -> dict:
    user = get_user(user_id)
    if not user:
        user = create_user(user_id)
    return user


def _reserve_stake(user_id: str, stake: int) -> int:
    balance = db_debit(user_id, stake)
    if balance is None:
        raise HTTPException(status_code=400, detail="Недостаточно средств")
    return balance


def _ensure_seed(user_id: str) -> dict:
    seed = get_seed(user_id)
    if seed:
        return seed
    rotate_seed(user_id, generate_server_seed(), generate_client_seed())
    return get_seed(user_id)


def _public_user(user: dict) -> dict:
    return {
        "user_id": user["user_id"],
        "username": user.get("username", ""),
        "balance": user["balance"],
        "created_at": user["created_at"],
    }


# --- Auth ---

@app.post("/api/auth/telegram")
def auth_telegram(data: TelegramAuthRequest):
    if not settings.bot_token:
        raise HTTPException(status_code=503, detail="Telegram auth is not configured")
    user_info = verify_telegram_init(data.initData)
    if not user_info or not user_info.get("id"):
        raise HTTPException(status_code=401, detail="Invalid Telegram signature")
    user_id = str(user_info["id"])
    username = " ".join(
        part for part in (user_info.get("first_name"), user_info.get("last_name")) if part
    )

    user = create_user(user_id, username)
    token = create_token(user_id)
    return {"token": token, "user": _public_user(user)}


@app.post("/api/auth/demo")
def auth_demo():
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="Demo mode is disabled")
    import random
    import string
    uid = "demo-" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
    user = create_user(uid, "Demo Player")
    token = create_token(uid)
    return {"token": token, "user": _public_user(user)}


# --- User ---

@app.get("/api/user")
def api_user(request: Request):
    uid = _auth(request)
    user = _get_or_create_user(uid)
    events = get_events(uid, 30)
    seed = get_seed(uid)
    return {
        "user": _public_user(user),
        "events": events,
        "seed": {
            "server_seed_hash": ProvablyFair.hash_seed(seed["server_seed"]) if seed else "",
            "client_seed": seed["client_seed"] if seed else "",
            "nonce": seed["nonce"] if seed else 0,
        } if seed else None,
    }


@app.post("/api/auth/guest")
def guest_auth():
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="Guest mode is disabled")
    import secrets
    uid = "guest-" + secrets.token_urlsafe(12)
    user = _get_or_create_user(uid)
    token = create_token(uid)
    return {"token": token, "user": _public_user(user)}


# --- Seeds ---

@app.post("/api/seed/rotate")
def rotate_seed_api(request: Request, data: SeedRotateRequest):
    uid = _auth(request)
    server_seed = generate_server_seed()
    client_seed = data.clientSeed or generate_client_seed()
    previous = rotate_seed(uid, server_seed, client_seed)
    response = {
        "server_seed_hash": ProvablyFair.hash_seed(server_seed),
        "client_seed": client_seed,
        "nonce": 0,
    }
    if previous:
        response["revealed_previous"] = {
            "server_seed": previous["server_seed"],
            "client_seed": previous["client_seed"],
            "nonce": previous["nonce"],
            "hash": ProvablyFair.hash_seed(previous["server_seed"]),
        }
    return response


@app.get("/api/seed/verify")
def verify_seed_api(request: Request):
    uid = _auth(request)
    seed = get_last_revealed_seed(uid)
    if not seed:
        raise HTTPException(status_code=404, detail="No revealed seed yet")
    return {
        "server_seed": seed["server_seed"],
        "client_seed": seed["client_seed"],
        "nonce": seed["nonce"],
        "hash": ProvablyFair.hash_seed(seed["server_seed"]),
    }


# --- Games ---

@app.post("/api/game/{game}/play")
def play_game(game: str, request: Request, data: GameRequest):
    uid = _auth(request)
    game_handler = all_games.get(game)
    if not game_handler:
        raise HTTPException(status_code=404, detail="Game not found")

    stake = data.stake
    choice = data.choice

    _get_or_create_user(uid)
    seed = _ensure_seed(uid)
    seed_data = {
        "server_seed": seed["server_seed"],
        "client_seed": seed["client_seed"],
        "nonce": seed["nonce"],
    }

    result = game_handler.play(stake=stake, choice=choice, seed_data=seed_data)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    _reserve_stake(uid, stake)
    if result["payout"]:
        db_credit(uid, result["payout"])
    delta = result["payout"] - stake
    add_event(uid, "game", result["text"], delta, game, str(seed["nonce"]) if seed else None)
    increment_nonce(uid)

    user = get_user(uid)
    return {
        "result": result,
        "delta": delta,
        "balance": user["balance"],
    }


@app.post("/api/game/mines/start")
def mines_start(request: Request, data: MinesStartRequest):
    uid = _auth(request)
    stake = data.stake
    mines = data.mines
    game = all_games.get("mines")

    _get_or_create_user(uid)
    seed = _ensure_seed(uid)
    seed_data = {
        "server_seed": seed["server_seed"],
        "client_seed": seed["client_seed"],
        "nonce": seed["nonce"],
    }
    _reserve_stake(uid, stake)
    session = game.start(uid, stake, mines, seed_data)
    if "error" in session:
        db_credit(uid, stake)
        raise HTTPException(status_code=400, detail=session["error"])

    add_event(uid, "game", f"Mines: начата игра на {stake}", -stake, "mines", str(seed["nonce"]))
    increment_nonce(uid)
    return {"session": session, "balance": get_user(uid)["balance"]}


@app.post("/api/game/mines/reveal")
def mines_reveal(request: Request, data: MinesRevealRequest):
    uid = _auth(request)
    cell = data.cell
    game = all_games.get("mines")

    result = game.reveal(uid, cell)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    if result["status"] == "boom":
        add_event(uid, "game", "Mines: мина! Проигрыш", 0, "mines")

    return {"result": result, "balance": get_user(uid)["balance"]}


@app.post("/api/game/mines/cashout")
def mines_cashout(request: Request):
    uid = _auth(request)
    game = all_games.get("mines")
    cashout = game.cashout(uid)
    if not cashout:
        raise HTTPException(status_code=400, detail="No active mines game")

    db_credit(uid, cashout["payout"])
    add_event(uid, "game", f"Mines: вывод {cashout['payout']}", cashout["payout"], "mines")
    return {"cashout": cashout, "balance": get_user(uid)["balance"]}


@app.post("/api/game/blackjack/start")
def bj_start(request: Request, data: BlackjackStartRequest):
    uid = _auth(request)
    stake = data.stake
    game = all_games.get("blackjack")

    _get_or_create_user(uid)
    _reserve_stake(uid, stake)
    result = game.start(uid, stake)
    if "error" in result:
        db_credit(uid, stake)

    if result["status"] in ("win", "lose", "push"):
        delta = result["payout"] - stake
        db_credit(uid, result["payout"])
        add_event(uid, "game", result["text"], delta, "blackjack")
        return {"result": result, "delta": delta, "balance": get_user(uid)["balance"]}

    return {"result": result, "balance": get_user(uid)["balance"]}


@app.post("/api/game/blackjack/hit")
def bj_hit(request: Request):
    uid = _auth(request)
    game = all_games.get("blackjack")
    result = game.hit(uid)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    if result["status"] in ("win", "lose", "push"):
        delta = result["profit"]
        if result["payout"]:
            db_credit(uid, result["payout"])
        add_event(uid, "game", result["text"], delta, "blackjack")
        return {"result": result, "delta": delta, "balance": get_user(uid)["balance"]}

    return {"result": result}


@app.post("/api/game/blackjack/double")
def bj_double(request: Request):
    uid = _auth(request)
    game = all_games.get("blackjack")
    result = game.double(uid)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    user = get_user(uid)
    extra_stake = result.get("extra_stake", 0)
    if user["balance"] < extra_stake:
        raise HTTPException(status_code=400, detail="Недостаточно средств для удвоения")
    db_debit(uid, extra_stake)
    payout = result.get("payout", 0)
    db_credit(uid, payout)
    delta = payout - extra_stake
    add_event(uid, "game", result["text"], delta, "blackjack")
    return {"result": result, "delta": delta, "balance": get_user(uid)["balance"]}


@app.post("/api/game/blackjack/stand")
def bj_stand(request: Request):
    uid = _auth(request)
    game = all_games.get("blackjack")
    result = game.stand(uid)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    delta = result["profit"]
    if result["payout"]:
        db_credit(uid, result["payout"])
    add_event(uid, "game", result["text"], delta, "blackjack")
    return {"result": result, "delta": delta, "balance": get_user(uid)["balance"]}


# --- Deposit ---

@app.post("/api/deposit")
def api_deposit(request: Request, data: DepositRequest):
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="Demo deposits are disabled")
    uid = _auth(request)
    amount = data.amount

    user = get_user(uid)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    new_balance = db_credit(uid, amount)
    add_event(uid, "deposit", f"Демо-пополнение +{amount}", amount, "wallet")
    return {
        "balance": new_balance,
        "amount": amount,
        "status": "ok",
    }


# --- Leaderboard & History ---

@app.get("/api/leaderboard")
def api_leaderboard():
    return {"leaderboard": get_leaderboard(20)}


@app.get("/api/history/{game:path}")
def api_history(game: str = ""):
    g = game if game and game != "all" else None
    return {"history": get_all_history(g, 50)}


@app.get("/api/crash/history")
def crash_history():
    return {"history": crash_game.history}


# --- WebSocket ---

async def crash_broadcast(data: dict):
    public_data = data
    if data.get("type") == "crash_result":
        results = data.get("results", {})
        for uid, result in results.items():
            if result["result"] == "cashout":
                if result.get("needs_payment"):
                    db_credit(uid, result["payout"])
                    player = crash_game.players.get(uid)
                    if player:
                        player["paid"] = True
                    add_event(
                        uid,
                        "game",
                        f"Самолет: автовывод x{result['multiplier']:.2f}",
                        result["profit"],
                        "crash",
                    )
            else:
                add_event(
                    uid,
                    "game",
                    f"Самолет: улетел на x{result['multiplier']:.2f}",
                    result["profit"],
                    "crash",
                )
        public_data = {key: value for key, value in data.items() if key != "results"}

    msg = json.dumps(public_data)
    for ws in list(_ws_clients):
        try:
            await ws.send_text(msg)
        except Exception:
            _ws_clients.discard(ws)


_ws_clients: set[WebSocket] = set()
crash_game.add_listener(crash_broadcast)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _ws_clients.add(ws)
    try:
        while True:
            data = await ws.receive_text()
            try:
                msg = json.loads(data)
            except json.JSONDecodeError:
                continue
            msg_type = msg.get("type", "")

            if msg_type == "crash_bet":
                token = msg.get("token", "")
                uid = verify_token(token)
                if not uid:
                    await ws.send_text(json.dumps({"type": "error", "message": "Auth failed"}))
                    continue
                stake = msg.get("stake", 0)
                auto = msg.get("autoCashout", None)
                if (
                    not isinstance(stake, int)
                    or isinstance(stake, bool)
                    or stake < settings.min_stake
                    or stake > settings.max_stake
                ):
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "message": f"Ставка должна быть от {settings.min_stake} до {settings.max_stake}",
                    }))
                    continue
                if auto is not None and (
                    not isinstance(auto, (int, float))
                    or isinstance(auto, bool)
                    or auto < 1.01
                    or auto > 1000
                ):
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "message": "Автовывод должен быть от 1.01 до 1000",
                    }))
                    continue
                try:
                    balance = _reserve_stake(uid, stake)
                except HTTPException:
                    await ws.send_text(json.dumps({"type": "error", "message": "Недостаточно средств"}))
                    continue
                if not crash_game.place_bet(uid, stake, float(auto) if auto is not None else None):
                    db_credit(uid, stake)
                    await ws.send_text(json.dumps({"type": "error", "message": "Ставки закрыты"}))
                    continue
                await ws.send_text(json.dumps({
                    "type": "crash_bet_accepted",
                    "stake": stake,
                    "balance": balance,
                }))

            elif msg_type == "crash_cashout":
                token = msg.get("token", "")
                uid = verify_token(token)
                if not uid:
                    await ws.send_text(json.dumps({"type": "error", "message": "Auth failed"}))
                    continue
                cashout = crash_game.cash_out(uid)
                if cashout:
                    new_balance = db_credit(uid, cashout["payout"])
                    add_event(
                        uid,
                        "game",
                        f"Самолет: вывод x{cashout['multiplier']:.2f}",
                        cashout["profit"],
                        "crash",
                    )
                    await ws.send_text(json.dumps({
                        "type": "crash_cashed",
                        "multiplier": cashout["multiplier"],
                        "payout": cashout["payout"],
                        "balance": new_balance,
                    }))
                else:
                    await ws.send_text(json.dumps({"type": "error", "message": "Не удалось вывести"}))

    except WebSocketDisconnect:
        pass
    finally:
        _ws_clients.discard(ws)


@app.get("/api/games/list")
def games_list():
    return {
        "games": [
            {"id": "crash", "name": "Самолет", "icon": "🚀", "color": "#8b4dff"},
            {"id": "roulette", "name": "Рулетка", "icon": "🎡", "color": "#ff4f6d"},
            {"id": "dice", "name": "Кубик", "icon": "🎲", "color": "#54e1ff"},
            {"id": "coin", "name": "Монета", "icon": "🪙", "color": "#ffd15c"},
            {"id": "mines", "name": "Майнс", "icon": "💣", "color": "#31e981"},
            {"id": "slots", "name": "Слоты", "icon": "🎰", "color": "#ff9c3d"},
            {"id": "blackjack", "name": "Блэкджек", "icon": "🃏", "color": "#ff4f6d"},
            {"id": "landing", "name": "Посадка", "icon": "🛩️", "color": "#54e1ff"},
            {"id": "sicbo", "name": "Кости (Sic Bo)", "icon": "🎲", "color": "#ffd15c"},
        ]
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse("index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
