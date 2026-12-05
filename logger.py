import os
import csv
import json
from datetime import datetime
from config import CSV_FILE

def log_to_csv(user_input, reasoning, action, need_analysis, api_result, final_reply, status="SUCCESS"):
    file_exists = os.path.isfile(CSV_FILE)
    action_str = json.dumps(action, ensure_ascii=False) if isinstance(action, (list, dict)) else str(action)
    
    with open(CSV_FILE, mode="a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        
        if not file_exists:
            writer.writerow([
                "Timestamp", "User_Input", "Reasoning", 
                "Detected_Action", "Need_Analysis", "API_Result", 
                "Final_Reply", "Status"
            ])
            
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            user_input,
            reasoning,
            action_str,
            need_analysis,
            api_result,
            final_reply,
            status
        ])