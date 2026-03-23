hereimport requests
import time
import os

# ===== CONFIG =====
BOT_TOKEN = os.environ.get("7780560232:AAFv2NS0cQxTLmBQkY7_8HX_rVG4trXf7I0")
CHANNEL_ID = int(os.environ.get("1003812831691"))
SEND_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

current_api = "https://draw.ar-lottery01.com/WinGo/WinGo_30S.json"
history_api = "https://draw.ar-lottery01.com/WinGo/WinGo_30S/GetHistoryIssuePage.json"

# ===== STATE =====
last_period = None
last_prediction = None
last_entry = None
last_pattern = None

wins = 0
loss = 0
win_streak = 0
loss_streak = 0
max_loss_streak = 0
prev_max_loss_streak = 0
max_loss_count = 0
max_streak_history = []

# ===== PATTERN STATS =====
pattern_stats = {
    "🔥 Overheat Dragon": {"win":0, "lose":0},
    "🐉 Dragon": {"win":0, "lose":0},
    "🔄 Zigzag": {"win":0, "lose":0},
    "⚖️ Big Overload": {"win":0, "lose":0},
    "⚖️ Small Overload": {"win":0, "lose":0},
    "⚡ Momentum BIG": {"win":0, "lose":0},
    "⚡ Momentum SMALL": {"win":0, "lose":0},
    "Random": {"win":0, "lose":0}
}

# ===== HELPER =====
def classify(n):
    return "BIG" if n >= 5 else "SMALL"

# ===== PREDICTION LOGIC =====
def predict(nums):
    bs = ["B" if n >= 5 else "S" for n in nums]
    scoreB = 0
    scoreS = 0
    patterns_detected = []
    strength = "Weak"
    last = bs[0]

    # --- Overheat Dragon ---
    streak_count = 1
    for i in range(len(bs)-1):
        if bs[i] == bs[i+1]:
            streak_count += 1
        else:
            break
    if streak_count >= 5:
        patterns_detected.append("🔥 Overheat Dragon")
        if last == "B": scoreS += 6
        else: scoreB += 6
        strength = "Strong"
    elif streak_count >= 3:
        patterns_detected.append("🐉 Dragon")
        if last == "B": scoreB += 4
        else: scoreS += 4
        strength = "Strong"

    # --- Zigzag ---
    if len(bs) >= 4 and bs[0]!=bs[1] and bs[1]!=bs[2] and bs[2]!=bs[3]:
        patterns_detected.append("🔄 Zigzag")
        if last=="B": scoreS += 3
        else: scoreB += 3
        if strength != "Strong": strength = "Medium"

    # --- Balance ---
    big_count = bs.count("B")
    small_count = bs.count("S")
    if big_count >= 7:
        patterns_detected.append("⚖️ Big Overload")
        scoreS += 3
    elif small_count >= 7:
        patterns_detected.append("⚖️ Small Overload")
        scoreB += 3

    # --- Momentum (last 5 numbers) ---
    last5 = bs[:5]
    if last5.count("B") >= 4: scoreB += 2; patterns_detected.append("⚡ Momentum BIG")
    if last5.count("S") >= 4: scoreS += 2; patterns_detected.append("⚡ Momentum SMALL")

    # --- Longer Trend (last 10 numbers) ---
    last10 = bs[:10]
    if last10.count("B") >= 7: scoreB += 1
    if last10.count("S") >= 7: scoreS += 1

    # --- Adaptive streak bias ---
    global loss_streak, last_prediction
    if last_prediction:
        if last_prediction == "BIG" and loss_streak >= 2: scoreB -= 1
        if last_prediction == "SMALL" and loss_streak >= 2: scoreS -= 1

    prediction = "BIG" if scoreB > scoreS else "SMALL"
    total = scoreB + scoreS
    confidence = (max(scoreB, scoreS)/total)*100 if total else 50

    # --- Weighted confidence for strong patterns ---
    if "🔥 Overheat Dragon" in patterns_detected: confidence += 5
    elif "🐉 Dragon" in patterns_detected: confidence += 3
    elif "⚖️ Big Overload" in patterns_detected or "⚖️ Small Overload" in patterns_detected: confidence -= 2
    confidence = min(confidence, 99)

    entry = "GO" if confidence >= 55 else "SKIP"
    pattern = ', '.join(patterns_detected) if patterns_detected else "Random"

    return prediction, pattern, confidence, strength, entry, bs

# ===== SEND MESSAGE =====
def send(msg):
    try:
        requests.post(SEND_URL, data={"chat_id": CHANNEL_ID, "text": msg})
    except:
        pass

# ===== MAIN LOOP =====
while True:
    try:
        current = requests.get(current_api).json()
        history = requests.get(history_api).json()
        period = current["current"]["issueNumber"]

        data = history["data"]["list"][:20]  # last 20 draws
        nums = [int(x["number"]) for x in data]

        latest_result = classify(nums[0])

        # --- CHECK PREVIOUS RESULT ---
        if last_prediction is not None and last_entry == "GO":
            if latest_result == last_prediction:
                wins += 1
                win_streak += 1
                loss_streak = 0
                status = "🟢 WIN"
            else:
                loss += 1
                loss_streak += 1
                win_streak = 0
                status = "🔴 LOSE"

                # --- Max loss streak ---
                if loss_streak > max_loss_streak:
                    prev_max_loss_streak = max_loss_streak
                    max_loss_streak = loss_streak
                    max_loss_count = 1
                    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                    max_streak_history.append({
                        "streak": max_loss_streak,
                        "timestamp": timestamp,
                        "wins_before_change": wins
                    })
                elif loss_streak == max_loss_streak:
                    max_loss_count += 1

            # --- UPDATE PATTERN STATS ---
            for p in last_pattern.split(", "):
                if p not in pattern_stats:
                    pattern_stats[p] = {"win":0, "lose":0}
                pattern_stats[p]["win" if latest_result==last_prediction else "lose"] += 1

            total = wins + loss
            accuracy = (wins / total) * 100 if total > 0 else 0

            # --- Max streak history text with time & wins ---
            history_text = ""
            for i, val in enumerate(max_streak_history, 1):
                history_text += f"{i}. Max Streak: {val['streak']} | Time: {val['timestamp']} | Wins before change: {val['wins_before_change']}\n"

            # --- Pattern accuracy text ---
            pattern_accuracy_text = ""
            for p, stats in pattern_stats.items():
                t = stats["win"] + stats["lose"]
                if t > 0:
                    acc = (stats["win"]/t)*100
                    pattern_accuracy_text += f"{p}: {acc:.1f}% ({stats['win']}W/{stats['lose']}L)\n"

            # --- SEND RESULT ---
            result_msg = f"""
📢 RESULT UPDATE

🆔 Period: {last_period}
🎯 Prediction: {last_prediction}
📊 Result: {latest_result}

🏆 Status: {status}

📊 Stats:
✔ Wins: {wins}
❌ Loss: {loss}
📈 Accuracy: {accuracy:.1f}%

🔥 Current Win Streak: {win_streak}
📉 Current Loss Streak: {loss_streak}

⚠️ Max Loss Streak: {max_loss_streak}
📌 Previous Max Loss: {prev_max_loss_streak}
🔁 Max Loss Count: {max_loss_count}

📚 Max Streak History:
{history_text}

🧩 Pattern Accuracy:
{pattern_accuracy_text}
"""
            send(result_msg)

        # --- PREVENT DUPLICATE ---
        if period == last_period:
            time.sleep(5)
            continue

        prediction, pattern, confidence, strength, entry, bs = predict(nums)
        last_pattern = pattern

        # --- SEND PREDICTION ---
        message = f"""
🎯 Wingo Prediction

🆔 Period: {period}

🔢 Last 20: {' '.join(map(str, nums))}
📊 Pattern: {' '.join(bs)}

🎯 Prediction: {prediction}
🧠 Logic: {pattern}
📈 Confidence: {confidence:.1f}%
💪 Strength: {strength}
🚦 Entry: {entry}
"""
        send(message)

        last_prediction = prediction
        last_period = period
        last_entry = entry

    except Exception as e:
        print("❌ Error:", e)

    time.sleep(30)
