import json
import pandas as pd

from config import (
    client,
    MODEL_NAME,
    ROUTER_SYSTEM_PROMPT,
    ANALYZE_SYSTEM_PROMPT,
    CHAT_SYSTEM_PROMPT,
)
from tools import get_current_time_info, get_stock_price, get_weather
from logger import log_to_csv


def run_single_prompt(user_input: str) -> dict:
    current_time_context = get_current_time_info()
    router_messages = [
        {"role": "system", "content": f"{ROUTER_SYSTEM_PROMPT}\n\n{current_time_context}"},
        {"role": "user", "content": user_input},
    ]

    res = client.chat.completions.create(
        model=MODEL_NAME,
        messages=router_messages,
        response_format={"type": "json_object"},
    )
    raw_response = res.choices[0].message.content

    try:
        data = json.loads(raw_response)
        tasks = data.get("tasks", [])
        need_analysis = data.get("need_analysis", False)

        actual_tools = []
        actual_args = []
        api_results = []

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
                analysis_messages = [
                    {"role": "system", "content": f"{ANALYZE_SYSTEM_PROMPT}\n\n{current_time_context}"},
                    {
                        "role": "user",
                        "content": f"คำถามผู้ใช้: {user_input}\nข้อมูลจริงจาก API: {combined_api_result}",
                    },
                ]
                analyze_res = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=analysis_messages,
                    timeout=15,
                )
                final_reply = analyze_res.choices[0].message.content
            else:
                final_reply = combined_api_result

            log_to_csv(user_input, "", tasks, need_analysis, combined_api_result, final_reply, status="SUCCESS")
        else:
            actual_action = "เรียก Chat"
            combined_api_result = ""
            chat_messages = [
                {"role": "system", "content": f"{CHAT_SYSTEM_PROMPT}\n\n{current_time_context}"},
                {"role": "user", "content": user_input},
            ]
            chat_res = client.chat.completions.create(
                model=MODEL_NAME,
                messages=chat_messages,
            )
            final_reply = chat_res.choices[0].message.content
            log_to_csv(user_input, "", [], False, "", final_reply, status="SUCCESS")

        return {
            "Actual_Action": actual_action,
            "Actual_Tools": ", ".join(actual_tools) if actual_tools else "ไม่เรียก Tools",
            "Actual_Arguments": json.dumps(actual_args, ensure_ascii=False) if actual_args else "{}",
            "Need_Analysis": need_analysis,
            "API_Result": combined_api_result,
            "Final_Reply": final_reply,
        }

    except json.JSONDecodeError:
        log_to_csv(user_input, "JSON_ERROR", [], False, "", raw_response, status="JSON_ERROR")
        return {
            "Actual_Action": "JSON_ERROR",
            "Actual_Tools": "-",
            "Actual_Arguments": "-",
            "Need_Analysis": False,
            "API_Result": "",
            "Final_Reply": raw_response,
        }


if __name__ == "__main__":
    df = pd.read_csv("pretest.csv")
    df.columns = df.columns.str.strip()

    results = []
    for idx, row in df.iterrows():
        prompt_text = str(row["User_Input"]).strip()
        print(f"[{idx + 1}/{len(df)}] กำลังทดสอบ: {prompt_text}")

        res = run_single_prompt(prompt_text)
        print(f"   -> Action: {res['Actual_Action']} | Tools: {res['Actual_Tools']} | Args: {res['Actual_Arguments']}")
        results.append(res)

    # นำผลลัพธ์จริงไปต่อท้ายคอลัมน์ Expected เดิมเพื่อเปิดเทียบใน CSV ได้เลย
    result_df = pd.concat([df, pd.DataFrame(results)], axis=1)
    result_df.to_csv("pretest_result.csv", index=False, encoding="utf-8-sig")
    print("\nเสร็จสิ้น! เปิดดูผลเทียบในไฟล์ pretest_result.csv ได้เลย")