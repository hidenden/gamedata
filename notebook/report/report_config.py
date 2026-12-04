from datetime import datetime


def get_config() -> dict:
    the_date = datetime(2026, 11, 29)
    date_str = the_date.strftime("%Y.%m.%d")

    return {
        "date": the_date,
        "year": the_date.year,
        "large": True,
        "description": f"任天堂の年末商戦始まりました:{date_str}ハード週販レポート",
    }
