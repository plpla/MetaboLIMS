from datetime import date


def get_formated_date():
        today = date.today()
        formatted_date = today.strftime("%Y%m%d")
        return formatted_date