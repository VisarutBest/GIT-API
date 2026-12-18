import requests
import yfinance as yf
from datetime import datetime

WMO_WEATHER_CODES = {
    0: "ท้องฟ้าแจ่มใส",
    1: "ท้องฟ้าโปร่งเป็นส่วนใหญ่",
    2: "มีเมฆบางส่วน",
    3: "มีเมฆมาก / ครึ้ม",
    45: "มีหมอก",
    48: "มีหมอกลงจัด",
    51: "ฝนปรอยๆ เล็กน้อย",
    53: "ฝนปรอยๆ ปานกลาง",
    55: "ฝนปรอยๆ หนาแน่น",
    56: "ฝนเยือกแข็งปรอยๆ",
    57: "ฝนเยือกแข็งปรอยๆ หนาแน่น",
    61: "ฝนตกเล็กน้อย",
    63: "ฝนตกปานกลาง",
    65: "ฝนตกหนัก",
    66: "ฝนเยือกแข็งเล็กน้อย",
    67: "ฝนเยือกแข็งหนัก",
    71: "หิมะตกเล็กน้อย",
    73: "หิมะตกปานกลาง",
    75: "หิมะตกหนัก",
    77: "เกล็ดหิมะ",
    80: "ฝนตกเป็นช่วงๆ เล็กน้อย",
    81: "ฝนตกเป็นช่วงๆ ปานกลาง",
    82: "ฝนตกหนักเป็นช่วงๆ",
    85: "หิมะตกเป็นช่วงๆ เล็กน้อย",
    86: "หิมะตกหนักเป็นช่วงๆ",
    95: "พายุฝนฟ้าคะนอง",
    96: "พายุฝนฟ้าคะนองพร้อมลูกเห็บเล็กน้อย",
    99: "พายุฝนฟ้าคะนองพร้อมลูกเห็บหนัก"
}

def get_current_time_info():
    now = datetime.now()
    days_th = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]
    months_th = [
        "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
        "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"
    ]
    day_name = days_th[now.weekday()]
    month_name = months_th[now.month - 1]
    year_be = now.year + 543

    return (
        f"[เวลาปัจจุบันตามเวลาจริง: วัน{day_name}ที่ {now.day} {month_name} "
        f"ค.ศ. {now.year} (พ.ศ. {year_be}) เวลา {now.strftime('%H:%M:%S')} น.]"
    )

def get_stock_price(tickers, data_type="summary", period="1mo"):
    """
    ดึงข้อมูลหุ้นจาก yfinance ตามประเภทที่ต้องการ:
    - summary: ราคาปัจจุบัน + ข้อมูลพื้นฐานสำคัญ (P/E, Market Cap, ปันผล, 52W High/Low)
    - history: ราคาย้อนหลัง (สรุปราคาเปิด/ปิด/สูงสุด/ต่ำสุด และ % เปลี่ยนแปลงในช่วง period)
    - analyst: ราคาเป้าหมายและคำแนะนำจากนักวิเคราะห์
    - financials: รายได้และกำไรสุทธิล่าสุดจากงบการเงิน
    - news: ข่าวล่าสุด 3 ข่าว
    """
    if isinstance(tickers, str):
        tickers = [tickers]

    results = []
    for ticker in tickers:
        try:
            stock = yf.Ticker(ticker)
            info = stock.info or {}
            name = info.get("shortName") or info.get("longName") or ticker.upper()
            currency = info.get("currency", "")

            if data_type == "summary":
                price = info.get("currentPrice") or info.get("regularMarketPrice")
                if not price:
                    results.append(f"- ไม่พบข้อมูลหุ้น {ticker.upper()}")
                    continue

                mcap = info.get("marketCap")
                mcap_str = f"{mcap:,.0f}" if mcap else "ไม่มีข้อมูล"
                pe = info.get("trailingPE")
                f_pe = info.get("forwardPE")
                div_yield = info.get("dividendYield")
                div_str = f"{div_yield * 100:.2f}%" if div_yield is not None else "ไม่มีข้อมูล"
                high_52 = info.get("fiftyTwoWeekHigh")
                low_52 = info.get("fiftyTwoWeekLow")
                sector = info.get("sector", "ไม่มีข้อมูล")

                results.append(
                    f"- {name} ({ticker.upper()}) | กลุ่ม: {sector}\n"
                    f"  • ราคาปัจจุบัน: {price:.2f} {currency}\n"
                    f"  • กรอบ 52 สัปดาห์: {low_52} - {high_52} {currency}\n"
                    f"  • Market Cap: {mcap_str} {currency}\n"
                    f"  • P/E (Trailing / Forward): {pe or 'N/A'} / {f_pe or 'N/A'}\n"
                    f"  • Dividend Yield: {div_str}"
                )

            elif data_type == "history":
                hist = stock.history(period=period)
                if hist.empty:
                    results.append(f"- ไม่พบราคาย้อนหลังของ {ticker.upper()} ในช่วง {period}")
                    continue

                start_price = hist["Close"].iloc[0]
                end_price = hist["Close"].iloc[-1]
                change_pct = ((end_price - start_price) / start_price) * 100
                max_price = hist["High"].max()
                min_price = hist["Low"].min()

                results.append(
                    f"- สรุปราคาย้อนหลัง {name} ({ticker.upper()}) ช่วง {period}:\n"
                    f"  • ราคาต้นช่วง -> ล่าสุด: {start_price:.2f} -> {end_price:.2f} {currency} ({change_pct:+.2f}%)\n"
                    f"  • สูงสุด/ต่ำสุดในช่วง: {max_price:.2f} / {min_price:.2f} {currency}"
                )

            elif data_type == "analyst":
                targets = stock.analyst_price_targets or {}
                rec = stock.recommendations_summary
                rec_text = "ไม่มีข้อมูล"
                if rec is not None and not rec.empty:
                    latest = rec.iloc[0]
                    rec_text = (
                        f"Strong Buy: {latest.get('strongBuy', 0)}, Buy: {latest.get('buy', 0)}, "
                        f"Hold: {latest.get('hold', 0)}, Sell: {latest.get('sell', 0)}, "
                        f"Strong Sell: {latest.get('strongSell', 0)}"
                    )

                results.append(
                    f"- มุมมองนักวิเคราะห์ {name} ({ticker.upper()}):\n"
                    f"  • ราคาปัจจุบัน: {targets.get('current', 'N/A')} | เป้าหมายเฉลี่ย: {targets.get('mean', 'N/A')} "
                    f"(ต่ำสุด: {targets.get('low', 'N/A')} / สูงสุด: {targets.get('high', 'N/A')})\n"
                    f"  • คำแนะนำล่าสุด: {rec_text}"
                )

            elif data_type == "financials":
                fin = stock.quarterly_income_stmt
                if fin is None or fin.empty:
                    results.append(f"- ไม่พบงบการเงินรายไตรมาสของ {ticker.upper()}")
                    continue

                latest_col = fin.columns[0]
                date_str = latest_col.strftime("%Y-%m-%d")
                rev = fin.loc["Total Revenue", latest_col] if "Total Revenue" in fin.index else None
                net_inc = fin.loc["Net Income", latest_col] if "Net Income" in fin.index else None

                rev_str = f"{rev:,.0f}" if rev is not None else "ไม่มีข้อมูล"
                net_str = f"{net_inc:,.0f}" if net_inc is not None else "ไม่มีข้อมูล"

                results.append(
                    f"- งบการเงินล่าสุด {name} ({ticker.upper()}) ณ วันที่ {date_str}:\n"
                    f"  • รายได้รวม (Total Revenue): {rev_str} {currency}\n"
                    f"  • กำไรสุทธิ (Net Income): {net_str} {currency}"
                )

            elif data_type == "news":
                news_list = stock.news or []
                if not news_list:
                    results.append(f"- ไม่พบข่าวล่าสุดของ {ticker.upper()}")
                    continue

                news_lines = [f"- ข่าวล่าสุด {name} ({ticker.upper()}):"]
                for item in news_list[:3]:
                    content = item.get("content", item)
                    title = content.get("title", "ไม่มีหัวข้อข่าว")
                    news_lines.append(f"  • {title}")
                results.append("\n".join(news_lines))

        except Exception as e:
            results.append(f"- ไม่สามารถดึงข้อมูลหุ้น {ticker.upper()} ได้ ({e})")

    return "\n".join(results)

def get_weather(cities):
    if isinstance(cities, str):
        cities = [cities]

    print(f"กำลังเรียกใช้ get_weather() ด้วย Cities: {cities}")
    results = []

    for city in cities:
        try:
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=en&format=json"
            print(f"ยิง API Geocoding ไปที่: {geo_url}")
            geo_res = requests.get(geo_url, timeout=10).json()

            if "results" in geo_res and len(geo_res["results"]) > 0:
                lat = geo_res["results"][0]["latitude"]
                lon = geo_res["results"][0]["longitude"]
                official_name = geo_res["results"][0]["name"]
                country = geo_res["results"][0].get("country", "")
                print(f"เจอพิกัด: ({lat}, {lon}) สำหรับ {official_name}, {country}")

                weather_url = (
                    f"https://api.open-meteo.com/v1/forecast"
                    f"?latitude={lat}&longitude={lon}"
                    f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m"
                    f"&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
                    f"&timezone=auto&forecast_days=1"
                )
                weather_res = requests.get(weather_url, timeout=10).json()

                current = weather_res.get("current", {})
                daily = weather_res.get("daily", {})

                temp = current.get("temperature_2m")
                feels_like = current.get("apparent_temperature")
                humidity = current.get("relative_humidity_2m")
                precip = current.get("precipitation")
                wind = current.get("wind_speed_10m")
                w_code = current.get("weather_code")
                weather_desc = WMO_WEATHER_CODES.get(w_code, f"รหัสสภาพอากาศ {w_code}")

                temp_max = daily.get("temperature_2m_max", [None])[0]
                temp_min = daily.get("temperature_2m_min", [None])[0]
                rain_prob = daily.get("precipitation_probability_max", [None])[0]
                rain_prob_text = f"{rain_prob}%" if rain_prob is not None else "ไม่มีข้อมูล"

                print(f"ดึงข้อมูลอากาศ {official_name} สำเร็จ")
                location_label = f"{official_name} ({country})" if country else official_name

                results.append(
                    f"- สภาพอากาศ {location_label}: {weather_desc}\n"
                    f"  • อุณหภูมิปัจจุบัน: {temp}°C (รู้สึกเหมือน {feels_like}°C) | สูงสุด/ต่ำสุดวันนี้: {temp_max}°C / {temp_min}°C\n"
                    f"  • ความชื้นสัมพัทธ์: {humidity}% | ความเร็วลม: {wind} กม./ชม.\n"
                    f"  • ปริมาณฝนปัจจุบัน: {precip} มม. | โอกาสเกิดฝนสูงสุดวันนี้: {rain_prob_text}"
                )
            else:
                results.append(f"- ไม่พบข้อมูลสภาพอากาศของเมือง {city}")
        except Exception as e:
            results.append(f"- ไม่สามารถดึงข้อมูลสภาพอากาศของ {city} ได้ ({e})")
    
    return "\n".join(results)