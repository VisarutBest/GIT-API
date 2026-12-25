import json
import re
import pandas as pd

import config
from config import (
    client,
    MODEL_NAME2,
    ROUTER_SYSTEM_PROMPT,
    ANALYZE_SYSTEM_PROMPT,
    CHAT_SYSTEM_PROMPT,
)
from tools import get_current_time_info, get_stock_price, get_weather
from logger import log_to_csv

# ดึงค่า Temperature จาก config.py (หากยังไม่ได้ตั้งใน config.py จะใช้ค่า Default ด้านหลังแทน)
TEMP_ROUTER = getattr(config, "TEMP_ROUTER", 0.0)
TEMP_ANALYZE = getattr(config, "TEMP_ANALYZE", 0.0)
TEMP_CHAT = getattr(config, "TEMP_CHAT", 0.0)


def get_history_for_row(idx: int, saved_turns: dict) -> list:
    """แนบประวัติแชทเฉพาะข้อที่ต้องอ้างอิงบทสนทนาก่อนหน้า"""
    # ข้อ 2 (index 1): จำแชทก่อนหน้านั้นได้ไหม
    if idx == 1:
        return [
            {"role": "user", "content": "สวัสดีครับ ผมชื่อเบส"},
            {"role": "assistant", "content": "สวัสดีครับคุณเบส ยินดีที่ได้รู้จักครับ"},
        ]
    # ข้อ 13 (index 12): เทียบราคา AAPL จากแชทก่อนหน้า (อ้างอิง index 6)
    if idx == 12 and 6 in saved_turns:
        return saved_turns[6]
    # ข้อ 25 (index 24): แชทต่อจากข้อก่อนหน้า (อ้างอิง index 23)
    if idx == 24 and 23 in saved_turns:
        return saved_turns[23]
    return []


def run_single_prompt(user_input: str, history: list = None) -> dict:
    history = history or []
    current_time_context = get_current_time_info()

    router_messages = (
        [{"role": "system", "content": f"{ROUTER_SYSTEM_PROMPT}\n\n{current_time_context}"}]
        + history
        + [{"role": "user", "content": user_input}]
    )

    res = client.chat.completions.create(
        model=MODEL_NAME2,
        messages=router_messages,
        temperature=TEMP_ROUTER,
        response_format={"type": "json_object"},
    )

    msg_obj = res.choices[0].message
    raw_response = msg_obj.content
    native_thinking = getattr(msg_obj, "reasoning", None) or ""

    try:
        data = json.loads(raw_response)
        json_reasoning = data.get("reasoning", "")

        # รวม Thinking / Reasoning ทั้งแบบ Native และแบบใน JSON
        thinking_parts = [p for p in [native_thinking.strip(), str(json_reasoning).strip()] if p]
        thinking_reasoning = "\n---\n".join(thinking_parts) if thinking_parts else "ไม่ได้ระบุเหตุผล"

        tasks = data.get("tasks", [])
        need_analysis = data.get("need_analysis", False)
        need_clarification = data.get("need_clarification", False)
        clarification_prompt = data.get("clarification_prompt", "")

        actual_tools = []
        actual_args = []
        api_results = []

        if need_clarification:
            actual_action = "ถามกลับให้ User ชี้แจงคำถาม"
            combined_api_result = ""
            clarify_messages = (
                [{"role": "system", "content": f"{CHAT_SYSTEM_PROMPT}\n\nหน้าที่ของคุณคือถามกลับผู้ใช้สั้นๆ อย่างสุภาพเพื่อเคลียร์ความไม่ชัดเจน ห้ามเดาคำตอบหรือสร้างตัวเลขเอง"}]
                + history
                + [{"role": "user", "content": f"ข้อความผู้ใช้: {user_input}\nประเด็นที่ต้องถามกลับ: {clarification_prompt or json_reasoning}"}]
            )
            clarify_res = client.chat.completions.create(
                model=MODEL_NAME2,
                messages=clarify_messages,
                temperature=TEMP_CHAT,
            )
            final_reply = clarify_res.choices[0].message.content
            log_to_csv(user_input, thinking_reasoning, [], False, "", final_reply, status="CLARIFICATION")

        if tasks:
            actual_action = "เรียก Tools"
            for task in tasks:
                action = task.get("action")
                if action == "get_stock_price":
                    tickers = task.get("tickers", [])
                    if tickers:
                        actual_tools.append("get_stock_price")
                        actual_args.append({"tickers": tickers})
                        api_results.append(get_stock_price(tickers))

                elif action == "get_weather":
                    cities = task.get("cities") or task.get("city")
                    if cities:
                        actual_tools.append("get_weather")
                        actual_args.append({"cities": cities})
                        api_results.append(get_weather(cities))

            combined_api_result = "\n".join(api_results)

            if need_analysis:
                analysis_messages = (
                    [{"role": "system", "content": f"{ANALYZE_SYSTEM_PROMPT}\n\n{current_time_context}"}]
                    + history
                    + [
                        {
                            "role": "user",
                            "content": f"คำถามผู้ใช้: {user_input}\nข้อมูลจริงจาก API: {combined_api_result}",
                        }
                    ]
                )
                analyze_res = client.chat.completions.create(
                    model=MODEL_NAME2,
                    messages=analysis_messages,
                    temperature=TEMP_ANALYZE,
                    timeout=15,
                )
                final_reply = analyze_res.choices[0].message.content
            else:
                final_reply = combined_api_result

            log_to_csv(user_input, thinking_reasoning, tasks, need_analysis, combined_api_result, final_reply, status="SUCCESS")
        else:
            actual_action = "เรียก History Chat" if history else "เรียก Chat"
            combined_api_result = ""
            chat_messages = (
                [{"role": "system", "content": f"{CHAT_SYSTEM_PROMPT}\n\n{current_time_context}"}]
                + history
                + [{"role": "user", "content": user_input}]
            )
            chat_res = client.chat.completions.create(
                model=MODEL_NAME2,
                messages=chat_messages,
                temperature=TEMP_CHAT,
            )
            final_reply = chat_res.choices[0].message.content
            log_to_csv(user_input, thinking_reasoning, [], False, "", final_reply, status="SUCCESS")

        # บันทึกประวัติแชทของข้อนี้ (แนบ Log ว่าเรียก Tool อะไร เผื่อข้อ 25 ถามย้อนหลัง)
        tool_log = f"\n[เรียกใช้ Tools: {actual_tools}, Args: {actual_args}]" if actual_tools else "\n[ไม่ได้เรียกใช้ Tools]"
        turn_history = [
            {"role": "user", "content": user_input},
            {"role": "assistant", "content": final_reply + tool_log},
        ]

        return {
            "Thinking_Reasoning": thinking_reasoning,
            "Actual_Action": actual_action,
            "Actual_Tools": ", ".join(actual_tools) if actual_tools else "ไม่เรียก Tools",
            "Actual_Arguments": json.dumps(actual_args, ensure_ascii=False) if actual_args else "{}",
            "Need_Analysis": need_analysis,
            "API_Result": combined_api_result,
            "Final_Reply": final_reply,
            "turn_history": turn_history,
        }

    except json.JSONDecodeError:
        log_to_csv(user_input, native_thinking or "JSON_ERROR", [], False, "", raw_response, status="JSON_ERROR")
        return {
            "Thinking_Reasoning": native_thinking or "JSON_ERROR",
            "Actual_Action": "JSON_ERROR",
            "Actual_Tools": "-",
            "Actual_Arguments": "-",
            "Need_Analysis": False,
            "API_Result": "",
            "Final_Reply": raw_response,
            "turn_history": [],
        }


if __name__ == "__main__":
    df = pd.read_csv("pretest.csv")
    df.columns = df.columns.str.strip()

    saved_turns = {}
    results = []

    for idx, row in df.iterrows():
        raw_prompt = str(row["User_Input"]).strip()
        # ตัดคำกำกับ "(แชทต่อจาก Row 25)" ออกก่อนส่งให้ LLM
        clean_prompt = re.sub(r"^\(แชทต่อจาก.*?\)\s*", "", raw_prompt).strip()
        history = get_history_for_row(idx, saved_turns)

        print(f"[{idx + 1}/{len(df)}] กำลังทดสอบ: {clean_prompt}")

        res = run_single_prompt(clean_prompt, history=history)
        saved_turns[idx] = res.pop("turn_history")  # เก็บประวัติไว้ใช้กับข้ออื่น แล้วลบออกจาก dict ก่อนลง CSV

        print(f"   -> Action: {res['Actual_Action']} | Tools: {res['Actual_Tools']} | Args: {res['Actual_Arguments']}")
        results.append(res)

    result_df = pd.concat([df, pd.DataFrame(results)], axis=1)
    result_df.to_csv("evaluation.csv", index=False, encoding="utf-8-sig")
    print("\nเสร็จสิ้น! เปิดดูผลเทียบในไฟล์ pretest_result.csv ได้เลย")