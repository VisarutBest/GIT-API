import json
from config import (
    client,
    MODEL_NAME,
    MAX_HISTORY,
    ROUTER_SYSTEM_PROMPT,
    ANALYZE_SYSTEM_PROMPT,
    CHAT_SYSTEM_PROMPT,
)
from logger import log_to_csv
from tools import get_current_time_info, get_stock_price, get_weather

messages_history = []

def run_chat():
    while True:
        user_input = input("User: ")

        if user_input.strip().lower() in ["exit", "quit", "ออก"]:
            print("Exit")
            break

        if user_input.strip().lower() in ["clear", "clear history", "ล้างประวัติ"]:
            messages_history.clear()
            print("ระบบ: ล้างประวัติการสนทนาเรียบร้อยแล้ว")
            continue

        if not user_input.strip():
            continue

        print("กำลังส่งคำถามไปยัง LLM เพื่อวิเคราะห์")
        current_time_context = get_current_time_info()

        router_messages = (
            [{"role": "system", "content": f"{ROUTER_SYSTEM_PROMPT}\n\n{current_time_context}"}]
            + messages_history[-MAX_HISTORY:]
            + [{"role": "user", "content": user_input}]
        )

        res = client.chat.completions.create(
            model=MODEL_NAME,
            messages=router_messages,
            response_format={"type": "json_object"}
        )

        message_obj = res.choices[0].message
        raw_response = message_obj.content
        native_reasoning = getattr(message_obj, "reasoning", None) or ""
        print(f"Raw Response จาก LLM:\n{raw_response}")

        try:
            data = json.loads(raw_response)
            json_reasoning = data.get("reasoning", "")
            thinking_parts = [p for p in [native_reasoning.strip(), str(json_reasoning).strip()] if p]
            reasoning = "\n---\n".join(thinking_parts) if thinking_parts else "ไม่ได้ระบุเหตุผล"

            tasks = data.get("tasks", [])
            need_analysis = data.get("need_analysis", False)
            need_clarification = data.get("need_clarification", False)
            clarification_prompt = data.get("clarification_prompt", "")

            print(f"Tasks ที่ถอดได้จาก JSON: '{tasks}' | Need Clarification: {need_clarification}")

            final_reply = ""
            combined_api_result = ""
            log_status = "SUCCESS"

            if need_clarification:
                print("ตรวจพบความไม่แน่นอน -> กำลังถามกลับผู้ใช้")
                clarify_messages = (
                    [{"role": "system", "content": (
                                f"{CHAT_SYSTEM_PROMPT}\n\n"
                                "หน้าที่ของคุณในรอบนี้คือ 'ถามกลับผู้ใช้สั้นๆ อย่างสุภาพ' เพื่อเคลียร์ความไม่แน่นอนก่อนดำเนินการต่อ\n"
                                "กติกา: ห้ามเดาคำตอบหรือสร้างตัวเลขราคา/สภาพอากาศขึ้นมาเอง "
                                "ให้ระบุจุดที่ยังไม่ชัดเจนหรือขัดแย้ง และเสนอตัวเลือกที่ชัดเจนเพื่อให้ผู้ใช้ยืนยัน"
                            )
                    }]
                    + messages_history[-MAX_HISTORY:]
                    + [{"role": "user",
                        "content": f"ข้อความผู้ใช้: {user_input}\nประเด็นที่ต้องถามกลับ: {clarification_prompt or reasoning}",}]
                )
                clarify_res = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=clarify_messages,
                )
                final_reply = clarify_res.choices[0].message.content
                log_status = "CLARIFICATION"
                print(f"AI: {final_reply}")

            elif tasks:
                api_results = []

                for task in tasks:
                    action = task.get("action") or task.get("tool")
                    args = task.get("arguments", {}) if isinstance(task.get("arguments"), dict) else {}

                    if action in ["get_stock_price", "get_stock_info"]:
                        # รองรับทั้ง "tickers", "symbol" หรือที่ซ้อนอยู่ใน "arguments"
                        tickers = (
                            task.get("tickers")
                            or args.get("tickers")
                            or args.get("symbol")
                            or task.get("symbol")
                        )
                        if isinstance(tickers, str):
                            tickers = [tickers]
                        print(f"ตรวจพบ Parameter 'ticker': {tickers}")
                        if tickers:
                            api_results.append(get_stock_price(tickers))

                    elif action == "get_weather":
                        # รองรับทั้ง "cities", "city", "location" หรือที่ซ้อนอยู่ใน "arguments"
                        cities = (
                            task.get("cities")
                            or task.get("city")
                            or args.get("cities")
                            or args.get("city")
                            or args.get("location")
                        )
                        if isinstance(cities, str):
                            cities = [cities]
                        print(f"ตรวจพบ Parameter 'city': {cities}")
                        if cities:
                            api_results.append(get_weather(cities))

                combined_api_result = "\n".join(api_results)

                if need_analysis:
                    print("คำถามต้องการการวิเคราะห์ต่อยอด -> กำลังส่งให้ LLM ประมวลผล")
                    try:
                        analysis_messages = (
                            [{"role": "system", "content": f"{ANALYZE_SYSTEM_PROMPT}\n\n{current_time_context}"}]
                            + messages_history[-MAX_HISTORY:]
                            + [{"role": "user", "content": f"คำถามผู้ใช้: {user_input}\nข้อมูลจริงจาก API: {combined_api_result}"}]
                        )
                        analyze_res = client.chat.completions.create(
                            model=MODEL_NAME,
                            messages=analysis_messages,
                            timeout=15
                        )
                        final_reply = analyze_res.choices[0].message.content
                        print(f"AI: {final_reply}")
                    except Exception as e:
                        print(f"ไม่สามารถวิเคราะห์ต่อยอดได้เนื่องจาก: {e}")
                        final_reply = combined_api_result
                        print(f"AI (ข้อมูลสำรอง): {combined_api_result}")
                else:
                    print("คำถามต้องการแค่ข้อมูลตรงๆ -> ข้ามการวิเคราะห์")
                    final_reply = combined_api_result
                    print(f"AI: {combined_api_result}")

            else:
                print("ไม่ได้เรียกใช้ API -> ส่งตอบแชททั่วไป")
                chat_messages = (
                    [{"role": "system", "content": f"{CHAT_SYSTEM_PROMPT}\n\n{current_time_context}"}]
                    + messages_history[-MAX_HISTORY:]
                    + [{"role": "user", "content": user_input}]
                )
                chat_res = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=chat_messages
                )
                final_reply = chat_res.choices[0].message.content
                print(f"AI: {final_reply}")

            log_to_csv(user_input, reasoning, tasks, need_analysis, combined_api_result, final_reply, status="SUCCESS")

            messages_history.append({"role": "user", "content": user_input})
            messages_history.append({"role": "assistant", "content": final_reply})

        except json.JSONDecodeError as e:
            print(f"JSONDecodeError: อ่าน JSON ไม่สำเร็จ - {e}")
            print("AI: เกิดข้อผิดพลาดในการอ่านข้อมูลจาก LLM")
            log_to_csv(user_input, f"JSONDecodeError: {e}", [], False, "", raw_response, status="JSON_ERROR")

if __name__ == "__main__":
    run_chat()