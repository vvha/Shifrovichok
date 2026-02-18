import pandas as pd
from io import BytesIO


class DocumentController:

    def __init__(self):
        pass

# raw_data - матрица из под sql
    @staticmethod
    async def create_summary(raw_data):

        # читаем SQL в DataFrame
        df = pd.DataFrame(raw_data, columns=raw_data[0].keys() if raw_data else [])

        # сохраняем в буфер как Excel
        output = BytesIO()
        df.to_excel(output, index=False, engine="openpyxl")
        output.seek(0)

        return output
