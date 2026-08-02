import urllib.parse
import sys


def decode_url_encoded(text: str) -> str:
    """
    Декодирует URL-кодированную строку в обычные символы.

    Args:
        text: URL-кодированная строка (например, "%F0%9F%87%AB%F0%9F%87%AE")

    Returns:
        Декодированная строка
    """
    try:
        # Декодируем URL-кодированную строку
        decoded = urllib.parse.unquote(text, encoding='utf-8')
        return decoded
    except Exception as e:
        return f"Ошибка декодирования: {e}"


def main():
    # Ваш пример
    encoded_text = '''vless://e56da856-25c4-4670-b69e-f7a0ae3da0a3@185.73.126.217:40017?authority=&encryption=none&fp=chrome&pbk=rUrK60nx6kbZummhe0lYwykQ1ZUZ2MD25rekGsiW0n0&security=reality&serviceName=&sid=d5ca582d54f95cd3&sni=shop.business.amazon.com&spx=%2F71da1e2bcb7c3a3&type=grpc#%F0%9F%94%80%20%E2%9C%85%20%D0%90%D0%92%D0%A2%D0%9E%20WIFI%20%F0%9F%9B%9C%20%7C%7C%20%D1%83%20%D0%B2%D0%B0%D1%81%2082%20%D0%B4%D0%BD%D0%B5%D0%B9%20%F0%9F%93%85
vless://e56da856-25c4-4670-b69e-f7a0ae3da0a3@185.73.126.217:60054?encryption=none&extra=%7B%22mode%22%3A%22auto%22%2C%22xPaddingBytes%22%3A%22100-1000%22%7D&fp=chrome&host=&mode=auto&path=%2F&pbk=muEJ8chX-EPdyf4Aby83S6tTijv9x4ZIkoJZtCfBRi0&security=reality&sid=36d8b090ed&sni=www.sony.com.vn&spx=%2F580de7b4c7a2d7d&type=xhttp&x_padding_bytes=100-1000#%F0%9F%87%B7%F0%9F%87%BA%202.1%20%D0%A0%D0%9E%D0%A1%D0%A1%D0%98%D0%AF%20YOUTUBE%20%D0%B1%D0%B5%D0%B7%20%D1%80%D0%B5%D0%BA%D0%BB%D0%B0%D0%BC%D1%8B%20%E2%9A%A1%EF%B8%8F%F0%9F%8C%90%E2%9A%93%EF%B8%8F
vless://e56da856-25c4-4670-b69e-f7a0ae3da0a3@185.73.126.217:8443?authority=&encryption=none&fp=chrome&pbk=rUrK60nx6kbZummhe0lYwykQ1ZUZ2MD25rekGsiW0n0&security=reality&serviceName=&sid=58c12b8d59d584&sni=huddles.amazon.com&spx=%2F71da1e2bcb7c3a3&type=grpc#%F0%9F%87%A9%F0%9F%87%AA%E2%9C%85%202.3%20%D0%93%D0%95%D0%A0%D0%9C%D0%90%D0%9D%D0%98%D0%AF
vless://e56da856-25c4-4670-b69e-f7a0ae3da0a3@185.73.126.217:2096?authority=&encryption=none&fp=chrome&pbk=U23MahntuQlZa-bB4Ji3emL1P_dzKVJA4D72Yd_6qgM&security=reality&serviceName=&sid=ce1d7004d0c80f25&sni=amazon.com&spx=%2F71da1e2bcb7c3a3&type=grpc#%F0%9F%87%AB%F0%9F%87%AE%20%E2%9C%85%202.3%20%D0%A4%D0%98%D0%9D%D0%9B%D0%AF%D0%9D%D0%94%D0%98%D0%AF
vless://e56da856-25c4-4670-b69e-f7a0ae3da0a3@185.73.126.217:41779?authority=&encryption=none&fp=chrome&pbk=NW0vMOD_Lr_fWwxky1Dz0S-_P9f3ssCgVwIX_n3wwEI&security=reality&serviceName=&sid=7c56&sni=amazon.com&spx=%2F71da1e2bcb7c3a3&type=grpc#%F0%9F%87%B7%F0%9F%87%BA%E2%9C%85%202.33%20%D0%A0%D0%9E%D0%A1%D0%A1%D0%98%D0%AF%20YOUTUBE%20%D0%B1%D0%B5%D0%B7%20%D1%80%D0%B5%D0%BA%D0%BB%D0%B0%D0%BC%D1%8B%20%E2%9A%A1%EF%B8%8F%F0%9F%8C%90%E2%9A%93%EF%B8%8F
vless://e56da856-25c4-4670-b69e-f7a0ae3da0a3@185.73.126.217:32922?authority=&encryption=none&fp=chrome&pbk=rUrK60nx6kbZummhe0lYwykQ1ZUZ2MD25rekGsiW0n0&security=reality&serviceName=&sid=58c12b8d59d584&sni=www.cdn.amazon.com&spx=%2F71da1e2bcb7c3a3&type=grpc#%F0%9F%87%A9%F0%9F%87%AA%E2%9C%85%202.34%20%D0%93%D0%95%D0%A0%D0%9C%D0%90%D0%9D%D0%98%D0%AF
vless://96f8ac09-cad8-400a-99a5-792a4d251b35@132.243.213.14:59718?encryption=none&fp=chrome&host=&mode=auto&path=%2F&pbk=9H43hNMwgEKdaEPA5WDnAqnD4tuMCszxB5IyKbdl9yE&security=reality&sid=1e70c569fe802747&sni=www.nvidia.com&spx=%2FG7xlhkS90QAxYOc&type=xhttp#%F0%9F%87%A9%F0%9F%87%AA%202.1%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D1%8F-82D,13H%E2%8F%B3
vless://30459cf9-16bf-4341-8658-bf52232db7ce@132.243.213.14:443?authority=&encryption=none&fp=chrome&pbk=9H43hNMwgEKdaEPA5WDnAqnD4tuMCszxB5IyKbdl9yE&security=reality&serviceName=&sid=1e70c569fe802747&sni=max.ru&spx=%2FZUabGcvCnX28uys&type=grpc#%F0%9F%87%A9%F0%9F%87%AA%E2%9C%85%202.33%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D1%8F-82D,13H%E2%8F%B3
vless://0e86f00e-3923-42ac-8af3-b3e60ad59e46@163.5.180.250:56000?authority=&encryption=none&fp=chrome&pbk=p7qz6NcAX3YI4uc0AtaoqemlcZR7XjWdjX8wiDZ3ZxI&security=reality&serviceName=&sid=d4b22360a3f6&sni=timeline.www.cloudflare.com&spx=%2F71da1e2bcb7c3a3&type=grpc#%F0%9F%87%A9%F0%9F%87%AA%E2%9C%85%201.2%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D0%B8-e25e4be6631c4c2aa4623d6704035c08.1%7C%E2%8F%B3550D
vless://d34a7a4f-32a2-405f-b427-6247f4bae644@163.5.180.250:56550?authority=&encryption=none&fp=chrome&pbk=J6xfHxAqY4sep-to7M-0l0glE3O-zCXcxOuHgWoAZW0&security=reality&serviceName=&sid=e1ca48af&sni=api.led.samsung.com&spx=%2F1a02758246ab7fd&type=grpc#%F0%9F%87%A9%F0%9F%87%AA%E2%9C%85%201.1%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D0%B8-e25e4be6631c4c2aa4623d6704035c08.2%7C%E2%8F%B3550D
vless://039052ae-2e41-528e-b698-b3e220ea2c38@127.0.0.1:9?encryption=none&security=none&type=tcp#%F0%9F%9A%A8%20%E2%AC%87%EF%B8%8F%20%D0%95%D0%A1%D0%9B%D0%98%20%D0%9D%D0%95%20%D0%A0%D0%90%D0%91%D0%9E%D0%A2%D0%90%D0%AE%D0%A2%20%D0%94%D0%A0%D0%A3%D0%93%D0%98%D0%95%20%20%E2%AC%87%EF%B8%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@r0q21mz25-xmjm.ru-a1.y-tun.com:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=api-maps.yandex.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@75f56d06-621c.kz.v-tun.com:7443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=amedia-vod.cdnvideo.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B3%F0%9F%87%B1%20%D0%9D%D0%B8%D0%B4%D0%B5%D1%80%D0%BB%D0%B0%D0%BD%D0%B4%D1%8B
vless://d677476d-edee-4124-8ab6-d71be69e91e9@178.248.238.133:10065?encryption=none&security=tls&sni=stream-1.kinograd.online&alpn=h3%2C%20h2%2C%20http%2F1.1&fp=firefox&type=ws&host=stream-1.kinograd.online&path=%2Flive%2Fstream%3Fmodule%3Dvideo-cdn%26app_client_id%3Dcc8c59b8-7c86-417b-a522-b0cc29fcc2f8#%F0%9F%87%B3%F0%9F%87%B1%20%D0%9D%D0%B8%D0%B4%D0%B5%D1%80%D0%BB%D0%B0%D0%BD%D0%B4%D1%8B
vless://d677476d-edee-4124-8ab6-d71be69e91e9@jagger-3-ru.zrw.rutube-cdn.com:443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=firefox&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B3%F0%9F%87%B1%20%D0%9D%D0%B8%D0%B4%D0%B5%D1%80%D0%BB%D0%B0%D0%BD%D0%B4%D1%8B
vless://d677476d-edee-4124-8ab6-d71be69e91e9@bd-zv57f16k-141b.msk.v-tun.com:50445?flow=xtls-rprx-vision&encryption=none&security=reality&sni=river-3-369.rtbcdn.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@ge171301-1624.46.vkproxy.com:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=amedia-vod.cdnvideo.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@bd-zv57f16k-141b.msk.v-tun.com:7443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=amedia-vod.cdnvideo.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@ge171301-1624.46.vkproxy.com:7443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=amedia-vod.cdnvideo.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@b0zm1-bz25-xmjm.cdn.mediavitrina.com:9443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=player.mediavitrina.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://3b4a5810-67f3-0067-9740-725176a92388@78.159.245.61:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=qq&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%B7%F0%9F%87%BA%20%F0%9F%8E%AE%20%E2%9A%A1%EF%B8%8F%200.1X%20-%20LTE%20%E2%84%9648%20-%20%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0
vless://3b4a5810-67f3-000b-9740-725176a92388@78.159.245.61:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=edge&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%AA%F0%9F%87%AA%20%F0%9F%8E%AE%20%E2%9A%A1%EF%B8%8F%200.1X%20-%20LTE%20%E2%84%9678%20-%20%D0%AD%D1%81%D1%82%D0%BE%D0%BD%D0%B8%D1%8F
vless://3b4a5810-67f3-001e-9740-725176a92388@78.159.245.15:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=qq&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%AB%F0%9F%87%AE%20%F0%9F%8E%AE%20%E2%9A%A1%EF%B8%8F%200.1X%20-%20LTE%20%E2%84%9685%20-%20%D0%A4%D0%B8%D0%BD%D0%BB%D1%8F%D0%BD%D0%B4%D0%B8%D1%8F
vless://3b4a5810-67f3-0012-9740-725176a92388@46.8.209.136:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=qq&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%A9%F0%9F%87%AA%20%F0%9F%8E%AE%20%E2%9A%A1%EF%B8%8F%200.1X%20-%20LTE%20%E2%84%9623%20-%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D1%8F
vless://3b4a5810-67f3-0009-9740-725176a92388@46.243.142.194:443?encryption=none&security=tls&sni=lk.x5.ru&fp=qq&pcs=7E%3ABF%3A82%3AA1%3A45%3A0A%3A82%3AB0%3AC2%3AFC%3AF2%3A84%3A71%3AC1%3A68%3AC7%3AD3%3A4D%3AD1%3A9E%3AFB%3AB8%3A0C%3ADC%3AC5%3AE9%3A21%3AF1%3AF5%3AA7%3AF3%3ADF&type=grpc&mode=gun&authority=&serviceName=x5.lk.v1.AccountService#%F0%9F%87%B8%F0%9F%87%AA%20%F0%9F%8E%AE%20%E2%9A%A1%EF%B8%8F%200.1X%20-%20LTE%20%E2%84%9689%20-%20%D0%A8%D0%B2%D0%B5%D1%86%D0%B8%D1%8F
vless://3b4a5810-67f3-4e95-9740-725176a92388@46.243.142.242:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=firefox&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%B3%F0%9F%87%B1%20%E2%9A%A1%EF%B8%8F%20LTE%20%D0%90%D0%B2%D1%82%D0%BE%20-%20%D0%9D%D0%B8%D0%B4%D0%B5%D1%80%D0%BB%D0%B0%D0%BD%D0%B4%D1%8B
vless://3b4a5810-67f3-0003-9740-725176a92388@78.159.240.83:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=qq&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%B5%F0%9F%87%B1%20%F0%9F%8E%AE%20%E2%AD%90%EF%B8%8F%200.1X%20-%20LTE%20%E2%84%967%20-%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
vless://3b4a5810-67f3-000a-9740-725176a92388@78.159.240.83:8443?flow=xtls-rprx-vision&encryption=none&security=reality&sni=rutube.ru&fp=qq&pbk=10rVZPoOUP1TlQviIAsQ_jAROX0fRQxH0C92nq_zGQc&sid=43dcff53849b81e6&type=tcp&headerType=none#%F0%9F%87%AA%F0%9F%87%AA%20%F0%9F%8E%AE%20%E2%9A%A1%EF%B8%8F%20LTE%20%D0%90%D0%B2%D1%82%D0%BE%20-%20%D0%AD%D1%81%D1%82%D0%BE%D0%BD%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@78.159.245.248:443?type=grpc&encryption=none&security=reality&sni=iv.kommersant.ru&fp=firefox&pbk=lCwVDvngXM3kLz86XpOJmZ46coOVaV7Kl7vB7cCPeQI&sid=a20d3ed244c76426&serviceName=grpc#%F0%9F%87%AB%F0%9F%87%AE%20%D0%A4%D0%B8%D0%BD%D0%BB%D1%8F%D0%BD%D0%B4%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@78.159.245.6:443?type=grpc&encryption=none&security=reality&sni=iv.kommersant.ru&fp=firefox&pbk=lCwVDvngXM3kLz86XpOJmZ46coOVaV7Kl7vB7cCPeQI&sid=a20d3ed244c76426&serviceName=grpc#%F0%9F%87%AB%F0%9F%87%AE%20%D0%A4%D0%B8%D0%BD%D0%BB%D1%8F%D0%BD%D0%B4%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@78.159.245.139:443?type=grpc&encryption=none&security=reality&sni=iv.kommersant.ru&fp=firefox&pbk=lCwVDvngXM3kLz86XpOJmZ46coOVaV7Kl7vB7cCPeQI&sid=a20d3ed244c76426&serviceName=grpc#%F0%9F%87%AB%F0%9F%87%AE%20%D0%A4%D0%B8%D0%BD%D0%BB%D1%8F%D0%BD%D0%B4%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@bd-zv57f16k-141b.msk.v-tun.com:50445?type=tcp&encryption=none&security=reality&flow=xtls-rprx-vision&sni=river-3-369.rtbcdn.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F#%F0%9F%87%A9%F0%9F%87%AA%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@bd-zv57f16k-141b.msk.v-tun.com:7443?type=tcp&encryption=none&security=reality&flow=xtls-rprx-vision&sni=amedia-vod.cdnvideo.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F#%F0%9F%87%A9%F0%9F%87%AA%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@46.8.209.145:8443?type=tcp&encryption=none&security=reality&flow=xtls-rprx-vision&sni=rutube.ru&fp=firefox&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F#%F0%9F%87%B8%F0%9F%87%AA%20%D0%A8%D0%B2%D0%B5%D1%86%D0%B8%D1%8F
vless://d677476d-edee-4124-8ab6-d71be69e91e9@75f56d06-621c.kz.v-tun.com:7443?type=tcp&encryption=none&security=reality&flow=xtls-rprx-vision&sni=amedia-vod.cdnvideo.ru&fp=qq&pbk=ZSzB9TQPGNcCiC0WLmciF5Jc8doJDvdRgbqTi8SCoEM&sid=a1b2c3d4e5f6789a&spx=%2F#%F0%9F%87%B0%F0%9F%87%BF%20%D0%9A%D0%B0%D0%B7%D0%B0%D1%85%D1%81%D1%82%D0%B0%D0%BD
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@87.239.104.97:7443?type=tcp&security=tls&sni=tworecord.speedload.ru&fp=firefox#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@5.188.114.113:8443?type=tcp&security=tls&sni=polyarthree.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@90.156.218.179:443?type=tcp&security=tls&sni=servour.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@79.174.95.188:7443?type=tcp&security=tls&sni=magic.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@185.91.54.224:7443?type=tcp&security=tls&sni=fiverecord.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@5.188.115.64:8443?type=tcp&security=tls&sni=polyarfour.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@109.120.191.129:8443?type=tcp&security=tls&sni=onerecord.speedload.ru&fp=firefox#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@185.91.54.96:8443?type=tcp&security=tls&sni=polyartwo.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@213.219.212.250:443?type=tcp&security=tls&sni=polyarsix.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@185.91.53.148:8443?type=tcp&security=tls&sni=polyarone.speedload.ru&fp=firefox&alpn=h2%2Chttp%2F1.1#%F0%9F%87%B5%F0%9F%87%B1%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.175.72:443?encryption=none&flow=xtls-rprx-vision&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=a20d3ed244c76426&type=tcp#%F0%9F%87%A9%F0%9F%87%AA%200.2%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%93%D0%B5%D1%80%D0%BC%D0%B0%D0%BD%D0%B8%D1%8F
trojan://EA7NWTsFS7yv-cNm-JM_GUN2DUuBgmHt@62.152.59.212:8443?security=tls&sni=plreverse.fastload.site&fp=randomized&alpn=h2%2Chttp%2F1.1&type=tcp#%F0%9F%87%B3%F0%9F%87%B1%200.7%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%9D%D0%B8%D0%B4%D0%B5%D1%80%D0%BB%D0%B0%D0%BD%D0%B4%D1%8B
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.141.97:443?encryption=none&flow=xtls-rprx-vision&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=a20d3ed244c76426&type=tcp#%F0%9F%87%B5%F0%9F%87%B1%200.10%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.141.97:8090?encryption=none&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=6b2f4e6ac9b1d2f0&type=xhttp&path=%2F&mode=auto#%F0%9F%87%B5%F0%9F%87%B1%200.14%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%9F%D0%BE%D0%BB%D1%8C%D1%88%D0%B0
vless://31490802-487f-46c0-88e2-f8ff9011662f@51.250.86.198:7443?encryption=none&flow=xtls-rprx-vision&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=a20d3ed244c76426&type=tcp#%F0%9F%87%B7%F0%9F%87%BA%200.33%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.163.193:443?encryption=none&flow=xtls-rprx-vision&security=reality&sni=eh.vk.com&fp=chrome&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=a20d3ed244c76426&type=tcp#%F0%9F%87%B7%F0%9F%87%BA%200.34%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@51.250.86.198:8443?encryption=none&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=6b2f4e6ac9b1d2f0&type=grpc&serviceName=grpc#%F0%9F%87%B7%F0%9F%87%BA%200.37%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@51.250.86.198:8090?encryption=none&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=6b2f4e6ac9b1d2f0&type=xhttp&path=%2F&mode=auto#%F0%9F%87%B7%F0%9F%87%BA%200.39%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.163.193:8090?encryption=none&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=6b2f4e6ac9b1d2f0&type=xhttp&path=%2F&mode=auto#%F0%9F%87%B7%F0%9F%87%BA%200.40%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.132.192:443?encryption=none&flow=xtls-rprx-vision&security=reality&sni=ads.x5.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=a20d3ed244c76426&type=tcp#%F0%9F%87%AB%F0%9F%87%AE%200.43%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A4%D0%B8%D0%BD%D0%BB%D1%8F%D0%BD%D0%B4%D0%B8%D1%8F
vless://31490802-487f-46c0-88e2-f8ff9011662f@84.201.132.192:8443?encryption=none&security=reality&sni=api-maps.yandex.ru&fp=qq&pbk=J5ITJbg5FQFembAfkogKHHQB6DigsFXQxK7xu-QMWUs&sid=6b2f4e6ac9b1d2f0&type=grpc&serviceName=grpc#%F0%9F%87%AB%F0%9F%87%AE%200.45%20%F0%9F%8F%B4%E2%80%8D%E2%98%A0%EF%B8%8F%20%D0%A4%D0%B8%D0%BD%D0%BB%D1%8F%D0%BD%D0%B4%D0%B8%D1%8F'''

    print("=" * 60)
    print("URL-ДЕКОДЕР")
    print("=" * 60)
    print(f"Закодированная строка: {encoded_text}")
    print("-" * 60)

    decoded = decode_url_encoded(encoded_text)
    print(f"Декодированная строка: {decoded}")
    print("=" * 60)

    # Дополнительная информация
    print("\nЧто было декодировано:")
    print(f"  %F0%9F%87%AB%F0%9F%87%AE → 🇫🇮 (флаг Финляндии)")
    print(f"  %20 → пробел")
    print(f"  %E2%9C%85 → ✅ (галочка)")
    print(f"  %20 → пробел")
    print(f"  2.3 → 2.3")
    print(f"  %20 → пробел")
    print(f"  %D0%A4%D0%98%D0%9D%D0%9B%D0%AF%D0%9D%D0%94%D0%98%D0%AF → ФИНЛЯНДИЯ")


if __name__ == "__main__":
    main()