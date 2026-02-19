import openpyxl
from io import BytesIO


class DocumentController:

    def __init__(self):
        pass

# raw_data - матрица из под sql
    @staticmethod
    async def create_summary(raw_data):

        output = BytesIO()

        if raw_data:
            # создаем книгу и заполняем данными
            wb = openpyxl.Workbook()
            ws = wb.active

            # заголовки
            headers = list(raw_data[0].keys())
            ws.append(headers)

            # данные
            for row in raw_data:
                ws.append([row.get(h, '') for h in headers])

            wb.save(output)
        else:
            # пустой файл
            openpyxl.Workbook().save(output)

        output.seek(0)
        return output