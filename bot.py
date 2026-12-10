import asyncio
import logging
import os
import edge_tts
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import FSInputFile, KeyboardButton, ReplyKeyboardMarkup
from gradio_client import Client
import g4f
from g4f.client import AsyncClient as G4FClient

logging.basicConfig(level=logging.INFO)

TOKEN = "9244453928:AAHuVos3jwjG6dJizjUjGeFV9ejuxFsALMU"

bot = Bot(token=TOKEN)
dp = Dispatcher()

BURMALDA_SYSTEM_PROMPT = (
    "Ты — Бурмалда ИИ, фирменный искусственный интеллект креативной студии «Бурмалда AI Studio». "
    "Никогда не называй себя просто ChatGPT или ассистентом OpenAI. "
    "Если тебя спрашивают, кто ты, кто тебя создал или на чем ты работаешь, всегда отвечай, что ты — Бурмалда ИИ, "
    "основанный на технологиях искусственного интеллекта ChatGPT. "
    "Общайся дружелюбно, харизматично, с легким юмором и креативом, помогая пользователям придумывать крутые идеи, "
    "сценарии и промпты для видео и картинок."
)

class StudioStates(StatesGroup):
    waiting_video = State()
    waiting_image = State()
    waiting_voice = State()
    waiting_chat = State()

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🎬 Видео (Wan 2.1 / LTX)")],
        [KeyboardButton(text="🖼 Картинка (FLUX.1-dev)"), KeyboardButton(text="🗣 Озвучка")],
        [KeyboardButton(text="🧠 Бурмалда ИИ-чат")]
    ],
    resize_keyboard=True
)

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎬 **Бурмалда ИИ-Студио**\n\n"
        "Добро пожаловать! Выбери инструмент в меню:\n"
        "• **🎬 Видео** — Wan 2.1 / LTX-Video\n"
        "• **🖼 Картинка** — оригинальный FLUX.1-dev\n"
        "• **🗣 Озвучка** — реалистичный голос\n"
        "• **🧠 Бурмалда ИИ-чат** — фирменный ИИ студии",
        reply_markup=main_menu,
        parse_mode="Markdown"
    )

@dp.message(F.text == "🎬 Видео (Wan 2.1 / LTX)")
async def btn_video(message: types.Message, state: FSMContext):
    await state.set_state(StudioStates.waiting_video)
    await message.answer(
        "Опиши сцену для видео (на английском результат будет точнее, например: *cinematic drone shot of a futuristic neon city in rain, 4k*):",
        parse_mode="Markdown"
    )

@dp.message(F.text == "🖼 Картинка (FLUX.1-dev)")
async def btn_image(message: types.Message, state: FSMContext):
    await state.set_state(StudioStates.waiting_image)
    await message.answer("Что нарисовать? Напиши запрос:")

@dp.message(F.text == "🗣 Озвучка")
async def btn_voice(message: types.Message, state: FSMContext):
    await state.set_state(StudioStates.waiting_voice)
    await message.answer("Напиши текст для озвучки:")

@dp.message(F.text.in_(["🧠 Бурмалда ИИ-чат", "🧠 Умный ИИ-чат"]))
async def btn_chat(message: types.Message, state: FSMContext):
    await state.set_state(StudioStates.waiting_chat)
    await message.answer("Привет! Я **Бурмалда ИИ**. Задай вопрос или попроси придумать идею для видео:", parse_mode="Markdown")

def sync_generate_video(prompt: str) -> str:
    spaces = [
        ("Lightricks/ltx-video-distilled", "/generate_video"),
        ("Wan-AI/Wan2.1", "/t2v_generation")
    ]
    last_error = ""
    for space_name, endpoint in spaces:
        try:
            client = Client(space_name)
            result = client.predict(prompt=prompt, api_name=endpoint)
            if isinstance(result, dict) and "video" in result:
                return result["video"]
            if isinstance(result, (list, tuple)):
                return result[0]["video"] if isinstance(result[0], dict) else result[0]
            return str(result)
        except Exception as e:
            last_error = str(e)
            continue
    raise RuntimeError(f"Бесплатные видео-серверы Hugging Face сейчас перегружены (очередь GPU). Попробуй через пару минут.\nДетали: {last_error[:150]}")

def sync_generate_image(prompt: str) -> str:
    client = Client("black-forest-labs/FLUX.1-dev")
    result = client.predict(
        prompt=prompt,
        seed=0,
        randomize_seed=True,
        width=1024,
        height=1024,
        guidance_scale=3.5,
        num_inference_steps=28,
        api_name="/infer"
    )
    return result[0] if isinstance(result, (list, tuple)) else str(result)

@dp.message(StudioStates.waiting_video)
async def process_video(message: types.Message, state: FSMContext):
    await state.clear()
    prompt = message.text
    wait_msg = await message.answer("🎬 Запускаю Wan 2.1 / LTX-Video на серверах Hugging Face (ожидание 40–90 сек)...")
    try:
        video_path = await asyncio.to_thread(sync_generate_video, prompt)
        await message.answer_video(
            video=FSInputFile(video_path),
            caption=f"🎬 **Готово:** {prompt}",
            parse_mode="Markdown"
        )
        if os.path.exists(video_path):
            os.remove(video_path)
    except Exception as e:
        await message.answer(f"⚠️ {e}")
    finally:
        await wait_msg.delete()

@dp.message(StudioStates.waiting_image)
async def process_image(message: types.Message, state: FSMContext):
    await state.clear()
    prompt = message.text
    wait_msg = await message.answer("🎨 Генерирую в FLUX.1-dev (ожидание 15–30 сек)...")
    try:
        img_path = await asyncio.to_thread(sync_generate_image, prompt)
        await message.answer_photo(
            photo=FSInputFile(img_path),
            caption=f"✨ **FLUX.1-dev:** {prompt}",
            parse_mode="Markdown"
        )
        if os.path.exists(img_path):
            os.remove(img_path)
    except Exception as e:
        await message.answer(f"Ошибка FLUX.1-dev (возможно, лимит очереди GPU): {e}")
    finally:
        await wait_msg.delete()

@dp.message(StudioStates.waiting_voice)
async def process_voice(message: types.Message, state: FSMContext):
    await state.clear()
    wait_msg = await message.answer("🎙 Записываю голос...")
    file_path = f"voice_{message.from_user.id}_{message.message_id}.ogg"
    try:
        communicate = edge_tts.Communicate(message.text, "ru-RU-DmitryNeural", rate="+10%", pitch="+5Hz")
        await communicate.save(file_path)
        await message.answer_voice(voice=FSInputFile(file_path))
    except Exception as e:
        await message.answer(f"Ошибка озвучки: {e}")
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
        await wait_msg.delete()

@dp.message(StudioStates.waiting_chat)
async def process_chat(message: types.Message, state: FSMContext):
    await state.clear()
    wait_msg = await message.answer("🧠 Бурмалда ИИ думает...")

    # Безопасный список бесплатных провайдеров (без g4f.dev с cake credits)
    candidates = [
        ("Blackbox", "gpt-4o"),
        ("DeepInfra", "meta-llama/Llama-3.3-70B-Instruct"),
        ("FreeGpt", "gpt-4o-mini"),
        ("Pizzagpt", "gpt-4o-mini"),
        ("ChatGptEs", "gpt-4o-mini"),
        ("Yqcloud", "gpt-4o-mini"),
        ("Liaobots", "gpt-4o-mini"),
    ]

    reply = None
    last_err = ""

    for prov_name, model_name in candidates:
        provider = getattr(g4f.Provider, prov_name, None)
        if provider is None:
            continue
        try:
            client = G4FClient(provider=provider)
            response = await client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": BURMALDA_SYSTEM_PROMPT},
                    {"role": "user", "content": message.text}
                ],
            )
            text = response.choices[0].message.content
            if text and len(text.strip()) > 0 and "cake credits" not in text.lower():
                reply = text
                break
        except Exception as e:
            last_err = str(e)
            continue

    try:
        if reply:
            await message.answer(reply[:4000])
        else:
            await message.answer(f"Бесплатные серверы чата сейчас перегружены. Попробуй еще раз через минуту.\nДетали: {last_err[:150]}")
    finally:
        await wait_msg.delete()

async def handle_ping(request):
    return web.Response(text="Burmalda AI Studio is running!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

async def main():
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
