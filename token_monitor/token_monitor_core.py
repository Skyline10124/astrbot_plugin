import csv
import os
from datetime import datetime, timedelta
from pathlib import Path


class TokenMonitor:
    def __init__(self, log_path="E:/Winfiles/Downfiles/token_monitor/usage_log.csv"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.log_path.exists():
            with open(self.log_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "timestamp", "model", "input_tokens",
                    "output_tokens", "total_tokens", "request_type", "user_id"
                ])

    def log_usage(self, model, input_tokens, output_tokens, request_type, user_id=None):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        total_tokens = input_tokens + output_tokens
        with open(self.log_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                timestamp, model, input_tokens,
                output_tokens, total_tokens, request_type, user_id
            ])

    def get_daily_summary(self, date=None):
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        daily_data = []
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row["timestamp"].startswith(date):
                        daily_data.append(row)
        except FileNotFoundError:
            return None
        if not daily_data:
            return None

        total_tokens = sum(int(row["total_tokens"]) for row in daily_data)
        model_stats = {}
        hourly_stats = {}
        for row in daily_data:
            model = row["model"]
            model_stats[model] = model_stats.get(model, 0) + int(row["total_tokens"])
            hour = row["timestamp"][:13] + ":00"
            hourly_stats[hour] = hourly_stats.get(hour, 0) + int(row["total_tokens"])

        lines = [
            "\n\U0001f4ca Token 用量日报 - " + date,
            "\u2500" * 30,
            "\u4eca\u65e5\u603b\u6d88\u8017\uff1a{:,} tokens".format(total_tokens),
            "",
            "\u6a21\u578b\u5206\u5e03\uff1a",
        ]
        for model, count in model_stats.items():
            pct = (count / total_tokens) * 100
            lines.append("  \u2022 {}\uff1a{:,} tokens ({:.1f}%)".format(model, count, pct))

        lines.append("")
        lines.append("\u65f6\u6bb5\u5206\u6790\uff1a")
        for hour, count in sorted(hourly_stats.items()):
            lines.append("  {}\uff1a{:,} tokens".format(hour[-5:], count))

        current_month = date[:7]
        monthly_total = 0
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row["timestamp"].startswith(current_month):
                        monthly_total += int(row["total_tokens"])
        except Exception:
            pass
        lines.append("")
        lines.append("\u672c\u6708\u7d2f\u8ba1\uff1a{:,} tokens".format(monthly_total))
        return "\n".join(lines)

    def get_monthly_report(self, year_month=None):
        if year_month is None:
            year_month = datetime.now().strftime("%Y-%m")
        monthly_data = []
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row["timestamp"].startswith(year_month):
                        monthly_data.append(row)
        except FileNotFoundError:
            return None
        if not monthly_data:
            return None

        total_tokens = sum(int(row["total_tokens"]) for row in monthly_data)
        daily_breakdown = {}
        model_breakdown = {}
        for row in monthly_data:
            d = row["timestamp"][:10]
            daily_breakdown[d] = daily_breakdown.get(d, 0) + int(row["total_tokens"])
            model = row["model"]
            model_breakdown[model] = model_breakdown.get(model, 0) + int(row["total_tokens"])

        lines = [
            "\U0001f4c8 {} Token \u7528\u91cf\u6708\u62a5".format(year_month),
            "\u603b\u6d88\u8017\uff1a{:,} tokens".format(total_tokens),
            "\u65e5\u5747\uff1a{:,} tokens".format(total_tokens // max(len(daily_breakdown), 1)),
            "",
            "\u6a21\u578b\u5206\u5e03\uff1a",
        ]
        for model, count in model_breakdown.items():
            pct = (count / total_tokens) * 100
            lines.append("  \u2022 {}\uff1a{:,} ({:.1f}%)".format(model, count, pct))
        lines.append("")
        lines.append("\u6d3b\u8dc3\u5929\u6570\uff1a{}".format(len(daily_breakdown)))
        return "\n".join(lines)


def log_token_usage(model, input_tokens, output_tokens, request_type="dialogue", user_id=None):
    monitor = TokenMonitor()
    monitor.log_usage(model, input_tokens, output_tokens, request_type, user_id)


def get_daily_token_report(date=None):
    return monitor.get_daily_summary(date)


def get_monthly_token_report(year_month=None):
    return monitor.get_monthly_report(year_month)