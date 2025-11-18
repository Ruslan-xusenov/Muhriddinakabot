import os
import json
import asyncio
from datetime import date, datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.filters.state import State, StatesGroup

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    print("Iltimos, TELEGRAM_BOT_TOKEN ni export qiling.")
    exit()

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Separate files for each user type
TEACHERS_FILE = "teachers.json"
ADMINS_FILE = "admins.json"
STUDENTS_FILE = "students.json"
GROUPS_FILE = "groups.json"
ATTENDANCE_FILE = "attendance.json"
PAYMENTS_FILE = "payments.json"

def load_json(file_path):
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_json(data, file_path):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

# Load data
TEACHERS = load_json(TEACHERS_FILE)
ADMINS = load_json(ADMINS_FILE)
STUDENTS = load_json(STUDENTS_FILE)
GROUPS = load_json(GROUPS_FILE)
ATTENDANCE = load_json(ATTENDANCE_FILE)
PAYMENTS = load_json(PAYMENTS_FILE)

# Combined for quick lookup
ALL_USERS = {**{k: {**v, 'type': 'teacher'} for k,v in TEACHERS.items()}, 
             **{k: {**v, 'type': 'admin'} for k,v in ADMINS.items()}, 
             **{k: {**v, 'type': 'student'} for k,v in STUDENTS.items()}}

class Registration(StatesGroup):
    waiting_for_role = State()
    waiting_for_name = State()

class TeacherGroup(StatesGroup):
    waiting_for_group_name = State()
    waiting_for_student_id = State()
    waiting_for_student_group = State()
    waiting_for_group_photo = State()
    waiting_for_telegram_link = State() # Yangi State

class TeacherPayment(StatesGroup):
    waiting_for_price = State()
    waiting_for_card = State()

class Payment(StatesGroup):
    waiting_for_screenshot = State()
    waiting_for_amount = State()
    
class TeacherEdit(StatesGroup):
    waiting_for_new_name = State()
    
class EditTeacherProfile(StatesGroup):
    waiting_for_name = State()
    waiting_for_card = State()
    waiting_for_price = State()

class EditStudentProfile(StatesGroup):
    waiting_for_name = State()

class EditGroup(StatesGroup):
    waiting_for_new_group_name = State()

class DeleteGroup(StatesGroup):
    confirm_delete = State()

class RemoveStudent(StatesGroup):
    confirm_remove = State()

class DeleteTelegramLink(StatesGroup): # Yangi State
    confirm_delete_link = State()

# Yangi State: natijalarni kiritish uchun
class EnterResults(StatesGroup):
    waiting_for_student_id = State()
    waiting_for_results = State()

def role_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Murabbiy", callback_data="role_murabbiy")],
        [InlineKeyboardButton(text="O'quvchi", callback_data="role_oquvchi")]
    ])

def student_panel_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Keldi/Ketdi", callback_data="student_attendance")],
        [InlineKeyboardButton(text="Natijalar", callback_data="student_results")],
        [InlineKeyboardButton(text="To'lov", callback_data="student_pay")],
        [InlineKeyboardButton(text="Profil", callback_data="student_profile")],
    ])

def teacher_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="👥 Guruhlarim", callback_data="teacher_groups")
    kb.button(text="📊 Natijalarni boshqarish", callback_data="manage_results") # Yangi tugma
    kb.button(text="👥 O'quvchilar guruhi", callback_data="teacher_student_group")
    kb.button(text="💳 To‘lovlar", callback_data="teacher_payments")
    kb.button(text="👤 Profil", callback_data="teacher_profile")
    kb.adjust(1)
    return kb.as_markup()

def teacher_payments_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="💳 Kartani o'zgartirish", callback_data="edit_teacher_card")
    kb.button(text="💰 Kurs narxini o'zgartirish", callback_data="edit_teacher_price")
    kb.button(text="🔙 Orqaga", callback_data="teacher")
    kb.adjust(1)
    return kb.as_markup()

def teacher_profile_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="✏️ Ismni o'zgartirish", callback_data="edit_teacher_name")
    kb.button(text="🔙 Orqaga", callback_data="teacher")
    kb.adjust(1)
    return kb.as_markup()

@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    if user_id in ALL_USERS:
        user_type = ALL_USERS[user_id]['type']
        role_map = {'teacher': 'Murabbiy', 'admin': 'Admin', 'student': 'O\'quvchi'}
        await message.answer(f"Siz allaqachon registratsiyadan o'tgansiz! Rolingiz: {role_map[user_type]}")
        return
    await message.answer("Salom! Sizning rolingizni tanlang:", reply_markup=role_keyboard())
    await state.set_state(Registration.waiting_for_role)

@dp.message(Command(commands=["teacher"]))
async def teacher_panel_cmd(message: types.Message):
    user_id = str(message.from_user.id)
    if user_id not in TEACHERS:
        await message.answer("Siz murabbiy emassiz!")
        return
    await message.answer("Murabbiy menyusi:", reply_markup=teacher_menu())

@dp.callback_query(lambda c: c.data == "teacher")
async def back_to_teacher_menu(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    if user_id not in TEACHERS:
        await callback.message.answer("Siz murabbiy emassiz!")
        return
    await callback.message.edit_text("Murabbiy menyusi:", reply_markup=teacher_menu())
    await state.clear()

@dp.message(Command(commands=["person"]))
async def student_panel_cmd(message: types.Message):
    user_id = str(message.from_user.id)
    if user_id not in STUDENTS:
        await message.answer("Siz o'quvchi emassiz!")
        return
    await message.answer("O'quvchi panel:", reply_markup=student_panel_keyboard())

@dp.callback_query(lambda c: c.data.startswith("role_"))
async def process_role(callback: types.CallbackQuery, state: FSMContext):
    role_map = {
        "role_murabbiy": "teacher",
        "role_oquvchi": "student"
    }
    role = role_map.get(callback.data)
    await state.update_data(role=role)
    await callback.message.answer(f"Tanlangan rol: {role}\nIltimos, ismingizni kiriting:")
    await state.set_state(Registration.waiting_for_name)

@dp.message(Registration.waiting_for_name)
async def process_name(message: types.Message, state: FSMContext):
    data = await state.get_data()
    role = data.get("role")
    user_id = str(message.from_user.id)
    
    if role == "teacher":
        TEACHERS[user_id] = {"name": message.text, "course_price": 0, "card_number": ""}
        save_json(TEACHERS, TEACHERS_FILE)
    elif role == "student":
        STUDENTS[user_id] = {"name": message.text, "results": {}, "monthly_paid": 0, "total_paid": 0, "due": 0}
        save_json(STUDENTS, STUDENTS_FILE)
    
    ALL_USERS[user_id] = {"name": message.text, "type": role}
    await message.answer(f"Registratsiyadan muvaffaqiyatli o'tdingiz!\nSizning rolingiz: {role}")
    await state.clear()

@dp.callback_query(lambda c: c.data == "teacher_set_price")
async def teacher_set_price_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Iltimos, kurs narxini kiriting (so‘m):")
    await state.set_state(TeacherPayment.waiting_for_price)

@dp.callback_query(lambda c: c.data == "teacher_set_card")
async def teacher_set_card_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Iltimos, karta raqamini kiriting:")
    await state.set_state(TeacherPayment.waiting_for_card)

@dp.message(TeacherPayment.waiting_for_price)
async def set_course_price(message: types.Message, state: FSMContext):
    try:
        price = int(message.text)
        user_id = str(message.from_user.id)
        TEACHERS[user_id]["course_price"] = price
        save_json(TEACHERS, TEACHERS_FILE)
        await message.answer(f"Kurs narxi o‘rnatildi: {price} so‘m")
    except ValueError:
        await message.answer("Iltimos, raqam kiriting!")
    await state.clear()

@dp.message(TeacherPayment.waiting_for_card)
async def set_course_card(message: types.Message, state: FSMContext):
    card = message.text.strip()
    user_id = str(message.from_user.id)
    TEACHERS[user_id]["card_number"] = card
    save_json(TEACHERS, TEACHERS_FILE)
    await message.answer(f"Karta raqami o‘rnatildi: {card}")
    await state.clear()

# --- Yangilangan "Guruhlarim" menyusi ---
@dp.callback_query(lambda c: c.data == "teacher_groups")
async def teacher_groups(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    if user_id not in TEACHERS:
        await callback.message.answer("Siz murabbiy emassiz!")
        return

    teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == user_id}
    
    # Yangi menyuni yaratish
    kb = InlineKeyboardBuilder()
    
    # Yangi guruh yaratish tugmasi
    kb.button(text="➕ Yangi guruh yaratish", callback_data="teacher_create_group")
    
    # Agar guruhlar bo'lsa, ularni qo'shamiz
    if teacher_groups:
        # Sarlavha matnini xabarga qo'shish orqali ko'rsatish kerak
        for gid, ginfo in teacher_groups.items():
            student_count = len(ginfo.get("students", []))
            kb.button(
                text=f"👥 {ginfo['name']} ({student_count} ta o'quvchi)",
                callback_data=f"view_group_{gid}"
            )
    
    # O'quvchi qo'shish tugmasi
    kb.button(text="➕ Guruhga o'quvchi qo'shish", callback_data="teacher_add_student")
    # Keldi/Ketdi tugmasi
    kb.button(text="✅ Keldi/Ketdi belgilash", callback_data="teacher_attendance")
    # Orqaga tugmasi
    kb.button(text="🔙 Orqaga", callback_data="teacher")
    
    kb.adjust(1)
    
    # Xabarni yuborish
    # Sarlavha matni xabarga qo'shildi
    await callback.message.edit_text("Guruhlarim menyusi:\n\n--- Mavjud guruhlar ---", reply_markup=kb.as_markup())
    await state.clear() # Yangi kontekstga o'tayotganimiz uchun holatni tozalaymiz

# --- Yangi "Natijalarni boshqarish" menyusi ---
@dp.callback_query(lambda c: c.data == "manage_results")
async def manage_results_menu(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    if user_id not in TEACHERS:
        await callback.message.answer("Siz murabbiy emassiz!")
        return

    # Murabbiyning barcha guruhlarini topamiz
    teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == user_id}

    if not teacher_groups:
        await callback.message.answer("Sizda hali guruhingiz yo'q.")
        return

    # Guruhlar ro'yxatini tugma sifatida yaratamiz
    buttons = []
    for gid, ginfo in teacher_groups.items():
        buttons.append([InlineKeyboardButton(text=ginfo["name"], callback_data=f"select_group_results_{gid}")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text("Natijalarni kiritish uchun guruh tanlang:", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("select_group_results_"))
async def select_student_for_results(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("select_group_results_", "")
    user_id = str(callback.from_user.id)

    # Guruh tegishliligini tekshiramiz
    if GROUPS.get(group_id, {}).get("teacher_id") != user_id:
        await callback.message.answer("Bu guruh sizniki emas!")
        return

    group_info = GROUPS[group_id]
    students = group_info.get("students", [])

    if not students:
        await callback.message.answer("Bu guruhda hali o'quvchilar yo'q.")
        return

    # O'quvchilar ro'yxatini tugma sifatida yaratamiz
    buttons = []
    for student_id in students:
        student_name = STUDENTS.get(student_id, {}).get("name", "Noma'lum")
        buttons.append([InlineKeyboardButton(text=student_name, callback_data=f"select_student_results_{student_id}")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text(f"Guruh: {group_info['name']}\nNatijalarni kiritish uchun o'quvchi tanlang:", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("select_student_results_"))
async def enter_results_prompt(callback: types.CallbackQuery, state: FSMContext):
    student_id = callback.data.replace("select_student_results_", "")
    student_name = STUDENTS.get(student_id, {}).get("name", "Noma'lum")

    await callback.message.answer(f"Endi <b>{student_name}</b> uchun natijalarni kiriting. Har bir fandan keyingi qatordan boshlab ballarni kiriting.\n\nMisol:\nMatematika: 85\nFizika: 90\nIngliz tili: 78")
    await state.update_data(target_student_id=student_id)
    await state.set_state(EnterResults.waiting_for_results)

@dp.message(EnterResults.waiting_for_results)
async def save_results(message: types.Message, state: FSMContext):
    data = await state.get_data()
    student_id = data.get("target_student_id")
    results_text = message.text.strip()

    if not student_id:
        await message.answer("Xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")
        await state.clear()
        return

    lines = [line.strip() for line in results_text.split("\n") if line.strip()]

    if not lines:
        await message.answer("Siz hech qanday natija kiritmadingiz. Iltimos, har bir qatorda alohida natijani kiriting.")
        return

    existing_results = STUDENTS.get(student_id, {}).get("results", [])
    updated_results = existing_results + lines

    if student_id in STUDENTS:
        STUDENTS[student_id]["results"] = updated_results
        save_json(STUDENTS, STUDENTS_FILE)
        await message.answer(f"✅ <b>{STUDENTS[student_id]['name']}</b> uchun yangi natijalar qo'shildi.", parse_mode="HTML")
    else:
        await message.answer("Xatolik: O'quvchi topilmadi.")

    await state.clear()

@dp.callback_query(lambda c: c.data == "student_results")
async def student_results(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    results = STUDENTS.get(user_id, {}).get("results", [])
    if not results:
        await callback.message.answer("Sizning natijalaringiz mavjud emas.")
        return

    numbered_results = [f"{i+1}. {result}" for i, result in enumerate(results)]
    msg = "Sizning natijalaringiz:\n" + "\n".join(numbered_results)
    await callback.message.answer(msg)

@dp.callback_query(lambda c: c.data == "teacher_student_group")
async def teacher_student_group_menu(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    if user_id not in TEACHERS:
        await callback.message.answer("Siz murabbiy emassiz!")
        return

    teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == user_id}

    if not teacher_groups:
        await callback.message.answer("Sizda hali guruhingiz yo'q.")
        return

    links_info = []
    for gid, ginfo in teacher_groups.items():
        link = ginfo.get("telegram_link", "")
        status = "✅ O'rnatilgan" if link else "❌ O'rnatilmagan"
        links_info.append(f"👥 {ginfo['name']}: {status}")

    # Xabarni yaratamiz
    info_text = "\n".join(links_info) if links_info else "Guruhingiz yo'q."
    caption = f"O'quvchilar telegram guruhi:\n\n{info_text}\n\nAmallar:"

    # Tugmalar
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Havola o'rnatish", callback_data="set_telegram_link")],
        [InlineKeyboardButton(text="🗑️ Havolani o'chirish", callback_data="delete_telegram_link")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="teacher")]
    ])

    await callback.message.edit_text(caption, reply_markup=kb)

@dp.callback_query(lambda c: c.data == "set_telegram_link")
async def set_telegram_link(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Iltimos, yangi Telegram guruh havolasini (kodini) kiriting. Misol uchun: 'https://t.me/+AbCdEfGhIjK' yoki 'AbCdEfGhIjK'")
    await state.set_state(TeacherGroup.waiting_for_telegram_link)

@dp.message(TeacherGroup.waiting_for_telegram_link)
async def process_telegram_link(message: types.Message, state: FSMContext):
    link = message.text.strip()
    user_id = str(message.from_user.id)

    # Havolani tekshirish (soddalashtirilgan)
    # "https://t.me/" yoki "t.me/" bilan boshlanmasa, faqat kod sifatida qabul qilamiz
    if link.startswith("https://t.me/+"):
        link_code = link.replace("https://t.me/+", "")
    elif link.startswith("t.me/+"):
        link_code = link.replace("t.me/+", "")
    elif link.startswith("https://t.me/joinchat/"):
        link_code = link.replace("https://t.me/joinchat/", "")
    elif link.startswith("t.me/joinchat/"):
        link_code = link.replace("t.me/joinchat/", "")
    elif len(link) > 0 and not (" " in link or link.startswith("http")):
        # Faqat kod berilgan bo'lsa
        link_code = link
    else:
        await message.answer("❌ Havola noto'g'ri. Iltimos, to'g'ri guruh havolasini kiriting yoki havola kodini (masalan, +AbCdEfGhIjK qismi) kiriting.")
        return

    if not link_code:
        await message.answer("❌ Havola kodini topib bo'lmadi. Iltimos, to'g'ri guruh havolasini kiriting.")
        return

    # Murabbiyning barcha guruhlarini topamiz
    teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == user_id}

    if not teacher_groups:
        await message.answer("Sizda hali guruhingiz yo'q.")
        await state.clear()
        return

    # Barcha guruhlarga havolani qo'shamiz
    for gid in teacher_groups:
        GROUPS[gid]["telegram_link"] = link_code

    save_json(GROUPS, GROUPS_FILE)
    await message.answer(f"✅ Telegram guruh havolasi barcha guruhlaringizga o'rnatildi: https://t.me/+{link_code}")
    await state.clear()

@dp.callback_query(lambda c: c.data == "delete_telegram_link")
async def delete_telegram_link_prompt(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Haqiqatdan ham barcha guruhlaringizdagi Telegram havolasini o'chirmoqchimisiz? Agar o'chirmoqchi bo'lsangiz, 'ha' deb yozing.")
    await state.set_state(DeleteTelegramLink.confirm_delete_link)

@dp.message(DeleteTelegramLink.confirm_delete_link)
async def confirm_delete_telegram_link(message: types.Message, state: FSMContext):
    confirmation = message.text.strip().lower()
    user_id = str(message.from_user.id)

    if confirmation == 'ha':
        # Murabbiyning barcha guruhlarini topamiz
        teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == user_id}

        # Barcha guruhlardan havolani o'chiramiz
        for gid in teacher_groups:
            if "telegram_link" in GROUPS[gid]:
                del GROUPS[gid]["telegram_link"]

        save_json(GROUPS, GROUPS_FILE)
        await message.answer("✅ Telegram guruh havolasi barcha guruhlaringizdan o'chirildi.")
    else:
        await message.answer("❌ O'chirish bekor qilindi.")

    await state.clear()

@dp.callback_query(lambda c: c.data == "teacher_create_group")
async def create_group(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Guruh nomini kiriting:")
    await state.set_state(TeacherGroup.waiting_for_group_name)

@dp.message(TeacherGroup.waiting_for_group_name)
async def process_group_name(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    if user_id not in TEACHERS:
        await message.answer("Siz murabbiy emassiz!")
        return
        
    group_id = str(len(GROUPS) + 1)
    GROUPS[group_id] = {
        "name": message.text,
        "teacher_id": user_id,
        "students": [],
        "photo": None,
        "telegram_link": None # Yangi maydon
    }
    save_json(GROUPS, GROUPS_FILE)
    await message.answer(f"Guruh yaratildi: {message.text} (ID: {group_id})")
    await state.clear()

@dp.callback_query(lambda c: c.data == "teacher_add_student")
async def add_student_to_group(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("O'quvchi Telegram ID sini kiriting:")
    await state.set_state(TeacherGroup.waiting_for_student_id)

@dp.message(TeacherGroup.waiting_for_student_id)
async def process_student_id(message: types.Message, state: FSMContext):
    student_id = str(message.text)
    
    if student_id not in STUDENTS:
        await message.answer("Bunday o'quvchi mavjud emas!")
        await state.clear() # Holatni tozalash kerak
        return
    
    teacher_id = str(message.from_user.id)
    if teacher_id not in TEACHERS:
        await message.answer("Siz murabbiy emassiz!")
        await state.clear() # Holatni tozalash kerak
        return
        
    await state.update_data(student_id=student_id)
    
    teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == teacher_id}
    buttons = [[InlineKeyboardButton(text=f"{ginfo['name']} (ID: {gid})", callback_data=f"group_select_{gid}")] 
               for gid, ginfo in teacher_groups.items()]
               
    if not buttons:
        await message.answer("Sizda hali guruhingiz yo'q.")
        await state.clear()
        return
        
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer("Qaysi guruhga qo'shishni xohlaysiz?", reply_markup=kb)
    await state.set_state(TeacherGroup.waiting_for_student_group)

@dp.callback_query(lambda c: c.data.startswith("group_select_"))
async def process_student_group(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    student_id = data.get("student_id")
    group_id = callback.data.replace("group_select_", "")
    
    teacher_id = str(callback.from_user.id)
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await callback.message.answer("Bu guruh sizniki emas!")
        await state.clear() # Holatni tozalash kerak
        return
        
    if student_id not in GROUPS[group_id]["students"]:
        GROUPS[group_id]["students"].append(student_id)
        save_json(GROUPS, GROUPS_FILE)
        await callback.message.answer(f"O'quvchi {STUDENTS[student_id]['name']} guruhga qo'shildi: {GROUPS[group_id]['name']}")
    else:
        await callback.message.answer("Bu o'quvchi allaqachon guruhda.")
    
    await state.clear()

@dp.callback_query(lambda c: c.data.startswith("view_group_"))
async def teacher_group_detail(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("view_group_", "")
    user_id = str(callback.from_user.id)
    
    if GROUPS.get(group_id, {}).get("teacher_id") != user_id:
        await callback.message.answer("Bu guruh sizniki emas!")
        return

    group_info = GROUPS[group_id]
    student_list = "\n".join([f"- {STUDENTS.get(sid, {}).get('name', 'Noma\'lum')}" for sid in group_info["students"]]) if group_info["students"] else "Hali o'quvchi qo'shilmagan"
    
    caption = f"👥 *Guruh: {group_info['name']} (ID: {group_id})*\n\n"
    caption += f"👤 *O'quvchilar:*\n{student_list}\n\n"
    # Telegram havolasi qo'shish
    link = group_info.get("telegram_link")
    if link:
        caption += f"🔗 *Telegram guruh havolasi:* https://t.me/+{link}\n\n"
    else:
        caption += f"🔗 *Telegram guruh havolasi:* O'rnatilmagan\n\n"
    caption += "Guruh bo'yicha amallar:"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Guruh nomini o'zgartirish", callback_data=f"edit_group_name_{group_id}")],
        [InlineKeyboardButton(text="🖼️ Guruh rasmini yangilash", callback_data=f"set_group_photo_{group_id}")],
        [InlineKeyboardButton(text="🗑️ Guruhni o'chirish", callback_data=f"confirm_delete_group_{group_id}")],
        [InlineKeyboardButton(text="👥 O'quvchilarni boshqarish", callback_data=f"manage_students_{group_id}")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="teacher_groups")]
    ])

    await callback.message.edit_text(caption, parse_mode="Markdown", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("view_group_photo_"))
async def view_group_photo(callback: types.CallbackQuery):
    group_id = callback.data.replace("view_group_photo_", "")
    user_id = str(callback.from_user.id)

    teacher_id = str(GROUPS.get(group_id, {}).get("teacher_id"))

    if teacher_id != user_id:
        await callback.answer("Bu guruh sizniki emas!", show_alert=True)
        return

    group_info = GROUPS[group_id]
    photo_id = group_info.get("photo")

    if photo_id:
        try:
            await bot.send_photo(chat_id=callback.from_user.id, photo=photo_id)
        except Exception:
            await callback.message.answer("❌ Rasmni olishda xatolik yuz berdi.")
    else:
        await callback.message.answer("Bu guruhda rasm o'rnatilmagan.")

@dp.callback_query(lambda c: c.data.startswith("set_group_photo_"))
async def teacher_set_group_photo(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("set_group_photo_", "")
    teacher_id = str(callback.from_user.id)
    
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await callback.message.answer("❌ Bu guruh sizniki emas!")
        return
        
    await state.update_data(current_group=group_id)
    await callback.message.answer("🖼 Iltimos, guruh rasmini yuboring (faqat rasm).")
    await state.set_state(TeacherGroup.waiting_for_group_photo)

@dp.message(TeacherGroup.waiting_for_group_photo, F.photo)
async def receive_group_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("current_group")

    if not group_id:
        await message.answer("❌ Guruh topilmadi!")
        await state.clear()
        return

    teacher_id = str(message.from_user.id)
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await message.answer("❌ Bu guruh sizniki emas!")
        await state.clear()
        return

    photo_id = message.photo[-1].file_id
    GROUPS[group_id]["photo"] = photo_id
    save_json(GROUPS, GROUPS_FILE)

    await message.answer("✅ Guruh rasmi saqlandi.")
    await state.clear()

@dp.callback_query(lambda c: c.data.startswith("edit_group_name_"))
async def edit_group_name(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("edit_group_name_", "")
    user_id = str(callback.from_user.id)
    
    if GROUPS.get(group_id, {}).get("teacher_id") != user_id:
        await callback.message.answer("❌ Bu guruh sizniki emas!")
        await state.clear()
        return

    await callback.message.answer(f"✏️ Guruh (ID: {group_id}) uchun yangi nom kiriting:")
    await state.update_data(current_group_id=group_id)
    await state.set_state(EditGroup.waiting_for_new_group_name)

@dp.message(EditGroup.waiting_for_new_group_name)
async def save_group_name(message: types.Message, state: FSMContext):
    new_name = message.text.strip()
    data = await state.get_data()
    group_id = data.get("current_group_id")
    
    if not new_name:
        await message.answer("❌ Iltimos, guruh nomini to'g'ri kiriting.")
        return

    if group_id not in GROUPS:
        await message.answer("❌ Guruh topilmadi.")
        await state.clear()
        return

    GROUPS[group_id]["name"] = new_name
    save_json(GROUPS, GROUPS_FILE)

    await message.answer(f"✅ Guruh nomi muvaffaqiyatli o'zgartirildi: *{new_name}*", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(lambda c: c.data.startswith("confirm_delete_group_"))
async def confirm_delete_group(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("confirm_delete_group_", "")
    user_id = str(callback.from_user.id)
    
    if GROUPS.get(group_id, {}).get("teacher_id") != user_id:
        await callback.message.answer("❌ Bu guruh sizniki emas!")
        await state.clear()
        return

    await callback.message.answer(f"🗑 Guruh '{GROUPS[group_id]['name']}'ni o'chirishni xohlaysizmi? O'chirilgandan keyin qaytarib bo'lmaydi. Agar o'chirmoqchi bo'lsangiz, 'ha' deb yozing.")
    await state.update_data(group_to_delete=group_id)
    await state.set_state(DeleteGroup.confirm_delete)

@dp.message(DeleteGroup.confirm_delete)
async def delete_group(message: types.Message, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("group_to_delete")
    confirmation = message.text.strip().lower()

    if confirmation == 'ha':
        del GROUPS[group_id]
        
        if group_id in ATTENDANCE:
            del ATTENDANCE[group_id]
        
        save_json(GROUPS, GROUPS_FILE)
        save_json(ATTENDANCE, ATTENDANCE_FILE)
        
        await message.answer(f"✅ Guruh (ID: {group_id}) muvaffaqiyatli o'chirildi.")
    else:
        await message.answer("❌ Guruh o'chirish bekor qilindi.")
    
    await state.clear()

@dp.callback_query(lambda c: c.data.startswith("manage_students_"))
async def manage_students(callback: types.CallbackQuery):
    group_id = callback.data.replace("manage_students_", "")
    user_id = str(callback.from_user.id)

    if GROUPS.get(group_id, {}).get("teacher_id") != user_id:
        await callback.message.answer("❌ Bu guruh sizniki emas!")
        return

    group_info = GROUPS[group_id]

    if not group_info["students"]:
        await callback.message.answer("Bu guruhda hali o'quvchilar yo'q.")
        return

    buttons = []
    for student_id in group_info["students"]:
        student_name = STUDENTS.get(student_id, {}).get("name", "Nomaʼlum")
        buttons.append([
            InlineKeyboardButton(
                text=f"❌ {student_name}",
                callback_data=f"remove_student_{group_id}_{student_id}"
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="🔙 Orqaga", callback_data=f"view_group_{group_id}")
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text(f"👥 O'quvchilar:", reply_markup=kb)

# Yangi funksiya: o'quvchini chiqarishni so'rash
@dp.callback_query(lambda c: c.data.startswith("remove_student_"))
async def remove_student(callback: types.CallbackQuery):
    parts = callback.data.split("_", 2)
    if len(parts) != 3:
        await callback.message.answer("❌ Xato ma'lumot.")
        return
    _, group_id, student_id = parts

    student_name = STUDENTS.get(student_id, {}).get("name", "Nomaʼlum")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Ha, chiqarish",
                callback_data=f"confirm_remove_student_{group_id}_{student_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Yo‘q",
                callback_data=f"manage_students_{group_id}"
            )
        ]
    ])

    await callback.message.edit_text(
        f"❓ <b>{student_name}</b> guruhdan chiqarilsinmi?",
        reply_markup=kb,
        parse_mode="HTML"
    )

# Yangi funksiya: o'quvchini guruhdan chiqarishni tasdiqlash
@dp.callback_query(lambda c: c.data.startswith("confirm_remove_student_"))
async def confirm_remove_student(callback: types.CallbackQuery):
    parts = callback.data.split("_", 2)
    if len(parts) != 3:
        await callback.message.answer("❌ Xato ma'lumot.")
        return
    _, group_id, student_id = parts

    teacher_id = str(callback.from_user.id)
    group = GROUPS.get(group_id)

    if not group or group.get("teacher_id") != teacher_id:
        await callback.answer("❌ Bu guruh sizniki emas!", show_alert=True)
        return

    if student_id in group.get("students", []):
        group["students"].remove(student_id)
        save_json(GROUPS, GROUPS_FILE)
        await callback.answer("✅ O'quvchi chiqarildi!", show_alert=True)
    else:
        await callback.answer("❌ O'quvchi topilmadi.", show_alert=True)
        return

    # Yangilangan ro'yxatni ko'rsatish (agar kerak bo'lsa)
    buttons = []
    for sid in group["students"]:
        name = STUDENTS.get(sid, {}).get("name", "Noma'lum")
        buttons.append([InlineKeyboardButton(text=f"❌ {name}", callback_data=f"remove_student_{group_id}_{sid}")])

    buttons.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data=f"view_group_{group_id}")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.edit_text(
        f"👥 O'quvchilarni boshqarish (Guruh: {group['name']}):",
        reply_markup=kb
    )

@dp.callback_query(lambda c: c.data == "teacher_attendance")
async def teacher_attendance(callback: types.CallbackQuery, state: FSMContext):
    teacher_id = str(callback.from_user.id)
    teacher_groups = {gid: ginfo for gid, ginfo in GROUPS.items() if ginfo["teacher_id"] == teacher_id}
    
    buttons = [[InlineKeyboardButton(text=ginfo["name"], callback_data=f"attendance_group_{gid}")] 
               for gid, ginfo in teacher_groups.items()]
               
    if not buttons:
        await callback.message.answer("Sizda hali guruhingiz yo'q.")
        return
        
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.answer("Guruhni tanlang:", reply_markup=kb)

# ... (boshqa funksiyalar saqlanadi) ...

@dp.callback_query(lambda c: c.data.startswith("attendance_group_"))
async def show_group_students_inline(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("attendance_group_", "")
    teacher_id = str(callback.from_user.id)
    
    # Verify teacher owns this group
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await callback.message.answer("Bu guruh sizniki emas!")
        return
        
    students = GROUPS[group_id]["students"]

    # Barcha o'quvchilarga hali belgi qo'yilmaganligini saqlash
    attendance_status = {s: None for s in students}
    await state.update_data(current_group=group_id, attendance_status=attendance_status)

    # Inline tugmalarni yaratish
    inline_kb = []
    for s in students:
        student_name = STUDENTS.get(s, {}).get("name", "Noma'lum")
        inline_kb.append([InlineKeyboardButton(text=student_name, callback_data=f"attend_{group_id}_{s}_none")])
    
    # Saqlash tugmasini qo'shish
    inline_kb.append([InlineKeyboardButton(text="✅ Saqlash", callback_data="attendance_save")])

    kb = InlineKeyboardMarkup(inline_keyboard=inline_kb)
    await callback.message.answer("O'quvchilar ro'yxati. Tugmani bosib Keldi/Kelmadi belgilang:", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("attend_"))
async def toggle_attendance(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    group_id, student_id, current = callback.data.split("_")[1:]

    # Statusni o'zgartirish
    new_status = "present" if current in ["none", "absent"] else "absent"
    attendance_status = data.get("attendance_status", {})
    attendance_status[student_id] = new_status
    await state.update_data(attendance_status=attendance_status)

    # Tugmalarni yangilash
    inline_kb = []
    for s in GROUPS[group_id]["students"]:
        status = attendance_status.get(s)
        student_name = STUDENTS.get(s, {}).get("name", "Noma'lum")
        text = f"{student_name} ✅" if status=="present" else f"{student_name} ❌" if status=="absent" else student_name
        inline_kb.append([InlineKeyboardButton(text=text, callback_data=f"attend_{group_id}_{s}_{status or 'none'}")])
    
    inline_kb.append([InlineKeyboardButton(text="✅ Saqlash", callback_data="attendance_save")])

    kb = InlineKeyboardMarkup(inline_keyboard=inline_kb)
    await callback.message.edit_reply_markup(reply_markup=kb)

@dp.callback_query(lambda c: c.data == "attendance_save")
async def save_attendance_inline(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("current_group")
    teacher_id = str(callback.from_user.id)
    
    # Verify teacher owns this group
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await callback.message.answer("Bu guruh sizniki emas!")
        return
        
    attendance_status = data.get("attendance_status", {})
    today = str(date.today())

    # Tekshirish: hech bo'lmaganda bitta o'quvchiga belgi qo'yilganmi?
    marked_students = {student_id: status for student_id, status in attendance_status.items() if status is not None}
    
    if not marked_students:
        await callback.message.answer("❌ Siz hali hech bir o'quvchiga belgi qo'ymadingiz. Iltimos, o'quvchilarga Keldi/Kelmadi deb belgilang.")
        return # Saqlashni to'xtatish

    # Barcha o'quvchilar uchun belgi qo'yilganligini tekshirish (Agar xohlasangiz, bu qismni olib tashlashingiz mumkin)
    students_in_group = set(GROUPS[group_id]["students"])
    marked_students_set = set(marked_students.keys())
    
    # Agar barcha o'quvchilarga belgi qo'yilmagan bo'lsa, qolganlarni "absent" qilish
    if marked_students_set != students_in_group:
        for student_id in students_in_group:
            if attendance_status.get(student_id) is None:
                attendance_status[student_id] = "absent"

    # Saqlash logikasi
    if group_id not in ATTENDANCE:
        ATTENDANCE[group_id] = {}

    for student_id, status in attendance_status.items():
        if student_id not in ATTENDANCE[group_id]:
            ATTENDANCE[group_id][student_id] = []
        # Agar bu kunga allaqachon yozuv bo'lsa, yangilash
        existing_entry_index = None
        for i, entry in enumerate(ATTENDANCE[group_id][student_id]):
            if entry["date"] == today:
                existing_entry_index = i
                break
        
        if existing_entry_index is not None:
            ATTENDANCE[group_id][student_id][existing_entry_index] = {"date": today, "status": status}
        else:
            ATTENDANCE[group_id][student_id].append({"date": today, "status": status})

    save_json(ATTENDANCE, ATTENDANCE_FILE)
    await callback.message.answer("Bugungi keldi/ketdi saqlandi ✅")
    await state.clear()
    
@dp.callback_query(lambda c: c.data == "student_attendance")
async def student_attendance(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    group_id = None
    for gid, ginfo in GROUPS.items():
        if user_id in ginfo["students"]:
            group_id = gid
            break

    if not group_id:
        await callback.message.answer("Siz hali guruhga qo‘shilmagansiz!")
        return

    today = str(date.today())
    records = ATTENDANCE.get(group_id, {}).get(user_id, [])
    status_today = "Ma'lumot mavjud emas"
    for entry in records:
        if entry["date"] == today:
            status_today = "✅ Keldi" if entry["status"] == "present" else "❌ Kelmadi"
            break
    await callback.message.answer(f"Bugungi keldi/ketdi holati: {status_today}")
    
@dp.callback_query(lambda c: c.data == "teacher_profile")
async def teacher_profile(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    user = TEACHERS.get(user_id)

    if not user:
        await callback.message.answer("Foydalanuvchi topilmadi.")
        return

    name = user.get("name", "Noma'lum")
    card = user.get("card_number", "Kiritilmagan")
    course_price = user.get("course_price", "Kiritilmagan")

    msg = (
        f"👤 *Murabbiy profili*\n"
        f"Ism: *{name}*\n"
        f"Karta: *{card}*\n"
        f"Kurs narxi: *{course_price} so‘m*\n"
    )

    await callback.message.edit_text(msg, parse_mode="Markdown", reply_markup=teacher_profile_menu())
    await state.clear()

@dp.callback_query(lambda c: c.data == "edit_teacher_name")
async def edit_teacher_name(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    if user_id not in TEACHERS:
        await callback.message.answer("Siz murabbiy emassiz!")
        await state.clear() # Holatni tozalash kerak
        return

    await callback.message.answer("Yangi ismingizni kiriting:")
    await state.set_state(TeacherEdit.waiting_for_new_name)
    
@dp.message(TeacherEdit.waiting_for_new_name)
async def save_new_teacher_name(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    new_name = message.text.strip()

    if not new_name:
        await message.answer("Iltimos, ismni to‘g‘ri kiriting.")
        return

    if user_id not in TEACHERS:
        await message.answer("Foydalanuvchi topilmadi.")
        await state.clear() # Holatni tozalash kerak
        return

    TEACHERS[user_id]["name"] = new_name
    save_json(TEACHERS, TEACHERS_FILE)

    await message.answer(f"✅ Ismingiz muvaffaqiyatli o‘zgartirildi: *{new_name}*", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(lambda c: c.data == "student_profile")
async def student_profile(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    user = STUDENTS.get(user_id)
    if not user:
        await callback.message.answer("Foydalanuvchi topilmadi!")
        return

    student_group = None
    teacher_id = None

    # Find the group the student belongs to
    for gid, g in GROUPS.items():
        if user_id in g.get("students", []):
            student_group = (gid, g["name"])
            teacher_id = g.get("teacher_id")
            # Telegram havolani ham olish
            telegram_link = g.get("telegram_link")
            break

    # If not in any group
    if not student_group:
        msg = (
            "⚠️ *Siz hali guruhga qo‘shilmagansiz!*\n\n"
            f"🆔 Sizning ID raqamingiz: `{user_id}`\n\n"
            "Iltimos, ushbu ID raqamingizni murabbiyga yuboring."
        )
        await callback.message.answer(msg, parse_mode="Markdown")
        return

    # For users in a group
    group_id, group_name = student_group
    teacher_card = ""
    course_price = 0
    monthly_paid = user.get("monthly_paid", 0)
    total_paid = user.get("total_paid", 0)

    if teacher_id:
        teacher_card = TEACHERS.get(teacher_id, {}).get("card_number", teacher_card)
        course_price = TEACHERS.get(teacher_id, {}).get("course_price", 0)
        teacher_name = TEACHERS.get(teacher_id, {}).get("name", "Noma'lum")
    else:
        teacher_name = "—"

    remaining = max(course_price - monthly_paid, 0)

    # Attendance
    today_status = "Ma'lumot yo‘q"
    last_month_attendance = []
    if group_id in ATTENDANCE:
        records = ATTENDANCE[group_id].get(user_id, [])
        for r in records:
            if r["date"] == str(date.today()):
                today_status = "✅ Keldi" if r["status"] == "present" else "❌ Kelmadi"
        
        # Get current month's records
        current_month = date.today().month
        current_year = date.today().year
        last_month_attendance = [r for r in records if datetime.strptime(r['date'], '%Y-%m-%d').month == current_month and datetime.strptime(r['date'], '%Y-%m-%d').year == current_year]

    payment_status = (
        f"💰 Kurs narxi: {course_price} so'm\n"
        f"✅ To‘langan: {monthly_paid} so'm\n"
        f"❌ Qolgan: {remaining} so'm\n\n"
        f"📌 *To‘lov uchun karta raqami:* `{teacher_card}`\n"
        "To‘lovni amalga oshirgandan so‘ng skrinshotni yuboring."
    )

    # Telegram havolani qo'shish
    telegram_link_text = f"\n👥 *Telegram guruh havolasi:* https://t.me/+{telegram_link}\n" if telegram_link else "\n👥 *Telegram guruh havolasi:* Hali o'rnatilmagan\n"

    caption = (
        f"👤 *Sizning ismingiz:* {user.get('name', 'Noma\'lum')}\n"
        f"👥 *Guruh:* {group_name}\n"
        f"👤 *Murabbiy:* {teacher_name}\n"
        f"💰 *Umumiy jami to‘langan:* {total_paid} so'm\n"
        f"{telegram_link_text}\n" # Havola qo'shildi
        f"{payment_status}\n\n"
        f"📌 *Bugungi davomati:* {today_status}\n"
        f"📅 *So'nggi 1 oylik davomati:*\n"
    )

    if last_month_attendance:
        for r in last_month_attendance:
            st = "✅" if r['status'] == "present" else "❌"
            caption += f"{r['date']}: {st}\n"
    else:
        caption += "Bu oy uchun ma'lumot yo‘q\n"

    # Ismni o'zgartirish tugmasi profil matnida
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Ismni o'zgartirish", callback_data="edit_student_name")]
    ])

    group_photo = GROUPS[group_id].get("photo")
    if group_photo:
        await bot.send_photo(
            chat_id=callback.from_user.id,
            photo=group_photo,
            caption=caption,
            parse_mode="Markdown",
            reply_markup=kb
        )
    else:
        await callback.message.answer(caption, parse_mode="Markdown", reply_markup=kb)

@dp.callback_query(lambda c: c.data == "edit_student_name")
async def edit_student_name(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Iltimos, yangi ismingizni kiriting:")
    await state.set_state(EditStudentProfile.waiting_for_name)

@dp.message(EditStudentProfile.waiting_for_name)
async def save_student_name(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    new_name = message.text.strip()

    if not new_name:
        await message.answer("❌ Iltimos, ismni to‘g‘ri kiriting.")
        return

    if user_id not in STUDENTS:
        await message.answer("❌ Foydalanuvchi topilmadi.")
        return

    STUDENTS[user_id]["name"] = new_name
    save_json(STUDENTS, STUDENTS_FILE)

    await message.answer(f"✅ Ismingiz muvaffaqiyatli o'zgartirildi: *{new_name}*", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(lambda c: c.data == "student_pay")
async def student_pay(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    user = STUDENTS.get(user_id, {})
    
    # Course price and paid amount
    monthly_paid = user.get("monthly_paid", 0)
    course_price = 0
    teacher_card = ""
    
    # Find group and teacher
    for gid, g in GROUPS.items():
        if user_id in g.get("students", []):
            teacher_id = g.get("teacher_id")
            if teacher_id:
                course_price = TEACHERS.get(teacher_id, {}).get("course_price", 0)
                teacher_card = TEACHERS.get(teacher_id, {}).get("card_number", teacher_card)
            break

    remaining = max(course_price - monthly_paid, 0)

    text = (
        f"Sizning to'lovingiz:\n"
        f"💰 Kurs narxi: {course_price} so'm\n"
        f"✅ To‘langan: {monthly_paid} so'm\n"
        f"❌ Qolgan: {remaining} so'm\n\n"
        f"To‘lov uchun karta raqami:\n"
        f"{teacher_card}\n\n"
        "To‘lovni amalga oshirgandan so‘ng skrinshotni yuboring."
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 To‘lov skrinshotini yuborish", callback_data="upload_payment")]
    ])

    await callback.message.answer(text, parse_mode="Markdown", reply_markup=kb)

@dp.callback_query(lambda c: c.data == "upload_payment")
async def ask_upload_payment(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Iltimos, to'lov skrinshotini yuboring (rasm ko‘rinishida).")
    await state.set_state(Payment.waiting_for_screenshot)

@dp.message(Payment.waiting_for_screenshot)
async def receive_payment_screenshot(message: types.Message, state: FSMContext):
    student_id = str(message.from_user.id)
    group_id = None
    teacher_id = None
    for gid, ginfo in GROUPS.items():
        if student_id in ginfo.get("students", []):
            group_id = gid
            teacher_id = ginfo.get("teacher_id")
            break

    if not group_id or not teacher_id:
        await message.answer("Siz hali guruhga qo'shilmagansiz yoki murabbiy topilmadi.")
        await state.clear()
        return

    photo = message.photo[-1]
    file_id = photo.file_id
    today = str(date.today())

    PAYMENTS.setdefault(student_id, [])
    attempt = {"date": today, "file_id": file_id, "group_id": group_id, "status": "pending", "amount": None}
    PAYMENTS[student_id].append(attempt)
    save_json(PAYMENTS, PAYMENTS_FILE)

    caption = f"To'lov skrinshoti: {today}\nO'quvchi: {STUDENTS.get(student_id, {}).get('name', student_id)}\nGuruh ID: {group_id}"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="To‘lov summasini yozish", callback_data=f"set_amount_{student_id}_{len(PAYMENTS[student_id])-1}")]
    ])

    try:
        await bot.send_photo(chat_id=int(teacher_id), photo=file_id, caption=caption, reply_markup=kb)
        await message.answer("Skrinshot murabbiyga yuborildi ✅")
    except Exception as e:
        await message.answer("Skrinshotni murabbiyga yuborishda xatolik yuz berdi.")
        print("send_photo error:", e)

    await state.clear()
    
@dp.callback_query(lambda c: c.data.startswith("set_amount_"))
async def set_payment_amount(callback: types.CallbackQuery, state: FSMContext):
    parts = callback.data.split("_")
    student_id = parts[2]
    index = int(parts[3])

    await state.update_data(student_id=student_id, index=index)
    await callback.message.answer("Iltimos, o‘quvchi to‘lovi summasini kiriting (so‘m):")
    await state.set_state(Payment.waiting_for_amount)
    
@dp.message(Payment.waiting_for_amount)
async def record_payment_amount(message: types.Message, state: FSMContext):
    data = await state.get_data()
    student_id = data.get("student_id")
    index = data.get("index")
    
    # Foydalanuvchidan kiritilgan matnni tozalash
    text = message.text.strip()
    
    try:
        # Matnni son (int) ga aylantirishga harakat qilish
        amount = int(text)
        
        # Agar kiritilgan son manfiy bo'lsa, xato hisoblanadi
        if amount < 0:
             await message.answer("❌ Iltimos, manfiy bo'lmagan summa kiriting!")
             return

        # To'lov ma'lumotlarini yangilash
        PAYMENTS[student_id][index]["status"] = "confirmed"
        PAYMENTS[student_id][index]["amount"] = amount
        save_json(PAYMENTS, PAYMENTS_FILE)

        STUDENTS.setdefault(student_id, {})
        STUDENTS[student_id]["payments"] = STUDENTS[student_id].get("payments", [])
        STUDENTS[student_id]["payments"].append({"date": PAYMENTS[student_id][index]["date"], "status": "confirmed", "amount": amount})

        # Monthly va total paid yangilash
        STUDENTS[student_id]["monthly_paid"] = STUDENTS[student_id].get("monthly_paid", 0) + amount
        STUDENTS[student_id]["total_paid"] = STUDENTS[student_id].get("total_paid", 0) + amount
        # Guruhdagi o'quvchini topish orqali kurs narxini aniqlash
        group_id = PAYMENTS[student_id][index].get("group_id")
        teacher_id = GROUPS.get(group_id, {}).get("teacher_id")
        course_price = TEACHERS.get(teacher_id, {}).get("course_price", 0)
        STUDENTS[student_id]["due"] = max(course_price - STUDENTS[student_id]["monthly_paid"], 0)

        save_json(STUDENTS, STUDENTS_FILE)

        await message.answer(f"To‘lov summasi {amount} so‘m sifatida yozildi ✅\n"
                             f"Shu oy to‘lovi: {STUDENTS[student_id]['monthly_paid']} so‘m\n"
                             f"Jami to‘langan: {STUDENTS[student_id]['total_paid']} so‘m")
        await state.clear()
        
    except ValueError:
        # Agar text son bo'lmasa yoki int() xatolik bersa
        await message.answer("❌ Iltimos, summani faqat raqam shaklida kiriting! Masalan: 500000")
    except Exception as e:
        # Boshqa kutilmagan xatoliklar uchun
        print(f"record_payment_amountda kutilmagan xato: {e}")
        await message.answer("❌ Xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")

def reset_monthly_paid():
    today_month = date.today().month
    for user_id, user in STUDENTS.items():
        if user.get("last_reset_month") != today_month:
            user["monthly_paid"] = 0
            user["last_reset_month"] = today_month
    save_json(STUDENTS, STUDENTS_FILE)
        
@dp.message(TeacherGroup.waiting_for_group_photo, F.photo)
async def receive_group_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("current_group")

    if not group_id:
        await message.answer("Guruh topilmadi!")
        await state.clear()
        return

    # Verify teacher owns this group
    teacher_id = str(message.from_user.id)
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await message.answer("Bu guruh sizniki emas!")
        await state.clear()
        return

    photo_id = message.photo[-1].file_id
    GROUPS[group_id]["photo"] = photo_id
    save_json(GROUPS, GROUPS_FILE)

    await message.answer("✅ Guruh rasmi saqlandi")
    await teacher_groups(message) # Guruhlarga qaytish
    await state.clear()

# Eski "Guruhlarim" tugmasi funksiyasi o'chirildi yoki yangilandi

@dp.callback_query(lambda c: c.data == "teacher_payments")
async def teacher_payments(callback: types.CallbackQuery, state: FSMContext):
    user_id = str(callback.from_user.id)
    if user_id not in TEACHERS:
        await callback.message.answer("Siz murabbiy emassiz!")
        return
    
    user = TEACHERS[user_id]
    name = user.get("name", "Noma'lum")
    card = user.get("card_number", "Kiritilmagan")
    course_price = user.get("course_price", "Kiritilmagan")

    msg = (
        f"💳 *To'lovlar sahifasi*\n"
        f"Ism: *{name}*\n"
        f"Karta: *{card}*\n"
        f"Kurs narxi: *{course_price} so‘m*\n"
    )

    await callback.message.edit_text(msg, parse_mode="Markdown", reply_markup=teacher_payments_menu())
    await state.clear()

@dp.callback_query(lambda c: c.data == "edit_teacher_card")
async def edit_teacher_card(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("💳 Yangi karta raqamingizni kiriting:")
    await state.set_state(EditTeacherProfile.waiting_for_card)
    
@dp.message(EditTeacherProfile.waiting_for_card)
async def save_teacher_card(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    new_card = message.text.strip()

    if not new_card.isdigit() or len(new_card) < 8:
        await message.answer("❌ Karta raqami noto‘g‘ri! Iltimos, faqat raqam kiriting.")
        return

    TEACHERS[user_id]["card_number"] = new_card
    save_json(TEACHERS, TEACHERS_FILE)

    await message.answer(f"✅ Karta raqami yangilandi: *{new_card}*", parse_mode="Markdown")
    await state.clear()
    
@dp.callback_query(lambda c: c.data == "edit_teacher_price")
async def edit_teacher_price(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("💰 Yangi kurs narxini kiriting (so‘mlarda):")
    await state.set_state(EditTeacherProfile.waiting_for_price)
    
@dp.message(EditTeacherProfile.waiting_for_price)
async def save_teacher_price(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    try:
        new_price = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Iltimos, faqat son kiriting (kurs narxi).")
        return

    TEACHERS[user_id]["course_price"] = new_price
    save_json(TEACHERS, TEACHERS_FILE)

    await message.answer(f"✅ Kurs narxi yangilandi: *{new_price} so‘m*", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(lambda c: c.data.startswith("teacher_set_group_photo_"))
async def teacher_set_group_photo(callback: types.CallbackQuery, state: FSMContext):
    group_id = callback.data.replace("teacher_set_group_photo_", "")
    teacher_id = str(callback.from_user.id)
    
    # Verify teacher owns this group
    if GROUPS.get(group_id, {}).get("teacher_id") != teacher_id:
        await callback.message.answer("Bu guruh sizniki emas!")
        return
        
    await state.update_data(current_group=group_id)
    await callback.message.answer("Iltimos, guruh rasmini yuboring (faqat rasm).")
    await state.set_state(TeacherGroup.waiting_for_group_photo)

async def main():
    reset_monthly_paid()
    print("Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())