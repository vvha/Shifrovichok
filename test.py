import datetime
import asyncio
import json
import secrets
import string

from backend.api.Router import create_subscription
from backend.services.interfaces import SubscriptionPeriod, IServerClient, Subscription
from backend.services.vpn_management.VPNManager import VPNManager
from backend.services.vpn_management.XUIServerClient import XUIServerClient

subs = [
    {
        "tg_id": 640743682,
        "created_at": "2026.02.13",
        "sub_uuid": "4ed1af89-c521-4101-92b4-aa35311ee0ff",
        "sub_id": "4ed1af89-c521-4101-92b4-aa35311ee0ff",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.12",
        "is_active": false
    },
    {
        "tg_id": 679907628,
        "created_at": "2026.02.13",
        "sub_uuid": "39adcfa2-f146-4a5e-ad2b-f3f29a3df52c",
        "sub_id": "39adcfa2-f146-4a5e-ad2b-f3f29a3df52c",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.12",
        "is_active": false
    },
    {
        "tg_id": 8235974995,
        "created_at": "2026.02.13",
        "sub_uuid": "45506a61-4824-4baf-9f4a-7b74ec35471a",
        "sub_id": "45506a61-4824-4baf-9f4a-7b74ec35471a",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.12",
        "is_active": false
    },
    {
        "tg_id": 5201796525,
        "created_at": "2026.02.13",
        "sub_uuid": "c986a15e-08a2-44d5-8b16-bef573ace250",
        "sub_id": "c986a15e-08a2-44d5-8b16-bef573ace250",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.15",
        "is_active": false
    },
    {
        "tg_id": 1135394877,
        "created_at": "2026.02.13",
        "sub_uuid": "123770e8-cdfe-4040-b546-d9caf1cd6a23",
        "sub_id": "123770e8-cdfe-4040-b546-d9caf1cd6a23",
        "updated_at": "2026.05.30",
        "expires_at": "2026.02.15",
        "is_active": false
    },
    {
        "tg_id": 5065872531,
        "created_at": "2026.02.13",
        "sub_uuid": "2513cd4e-1e26-4e43-a156-e7661900502a",
        "sub_id": "2513cd4e-1e26-4e43-a156-e7661900502a",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.21",
        "is_active": false
    },
    {
        "tg_id": 563995283,
        "created_at": "2026.02.13",
        "sub_uuid": "57918003-97cf-4ae3-ad1e-1e3cc3c98b58",
        "sub_id": "57918003-97cf-4ae3-ad1e-1e3cc3c98b58",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.23",
        "is_active": false
    },
    {
        "tg_id": 5221676212,
        "created_at": "2026.02.13",
        "sub_uuid": "31bd505d-49ea-4f1d-9cba-bab20ca7abb6",
        "sub_id": "31bd505d-49ea-4f1d-9cba-bab20ca7abb6",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.24",
        "is_active": false
    },
    {
        "tg_id": 5213153710,
        "created_at": "2026.02.13",
        "sub_uuid": "0c8a31cb-281e-4c79-9fca-24f04ae391fe",
        "sub_id": "0c8a31cb-281e-4c79-9fca-24f04ae391fe",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.26",
        "is_active": false
    },
    {
        "tg_id": 945368388,
        "created_at": "2026.02.14",
        "sub_uuid": "baec47e2-d924-4070-a1b6-9186d9308ed5",
        "sub_id": "baec47e2-d924-4070-a1b6-9186d9308ed5",
        "updated_at": "2026.03.22",
        "expires_at": "2026.02.28",
        "is_active": false
    },
    {
        "tg_id": 689567544,
        "created_at": "2026.02.13",
        "sub_uuid": "46805ec4-feca-41a1-a09b-0853a21cc45f",
        "sub_id": "46805ec4-feca-41a1-a09b-0853a21cc45f",
        "updated_at": "2026.03.22",
        "expires_at": "2026.03.05",
        "is_active": false
    },
    {
        "tg_id": 1517874682,
        "created_at": "2026.02.13",
        "sub_uuid": "e75b5459-8a2b-4c2f-b8ce-5e1c6360714a",
        "sub_id": "e75b5459-8a2b-4c2f-b8ce-5e1c6360714a",
        "updated_at": "2026.03.22",
        "expires_at": "2026.03.15",
        "is_active": false
    },
    {
        "tg_id": 1086126136,
        "created_at": "2026.02.15",
        "sub_uuid": "acaf9716-c03e-429b-a7c9-193913efd9d1",
        "sub_id": "acaf9716-c03e-429b-a7c9-193913efd9d1",
        "updated_at": "2026.03.22",
        "expires_at": "2026.03.17",
        "is_active": false
    },
    {
        "tg_id": 72364,
        "created_at": "2026.02.22",
        "sub_uuid": "e56a65f5-9ba7-4c24-91ee-6bd19761a742",
        "sub_id": "e56a65f5-9ba7-4c24-91ee-6bd19761a742",
        "updated_at": "2026.04.08",
        "expires_at": "2026.04.08",
        "is_active": false
    },
    {
        "tg_id": 541465632,
        "created_at": "2026.02.16",
        "sub_uuid": "67a92e1d-ffa4-42bb-93a4-91cbd961a3c3",
        "sub_id": "67a92e1d-ffa4-42bb-93a4-91cbd961a3c3",
        "updated_at": "2026.04.23",
        "expires_at": "2026.04.22",
        "is_active": false
    },
    {
        "tg_id": 740585154,
        "created_at": "2026.02.14",
        "sub_uuid": "283db97a-bc0b-4922-896c-9dbf3d17e1ec",
        "sub_id": "283db97a-bc0b-4922-896c-9dbf3d17e1ec",
        "updated_at": "2026.05.12",
        "expires_at": "2026.05.13",
        "is_active": false
    },
    {
        "tg_id": 996602913,
        "created_at": "2026.02.14",
        "sub_uuid": "44150faa-969f-4e9a-82e5-1ab2e2a35e23",
        "sub_id": "44150faa-969f-4e9a-82e5-1ab2e2a35e23",
        "updated_at": "2026.06.07",
        "expires_at": "2026.05.16",
        "is_active": false
    },
    {
        "tg_id": 1375097986,
        "created_at": "2026.03.18",
        "sub_uuid": "614dacb8-ff9e-4960-87be-12fc7080b7fc",
        "sub_id": "614dacb8-ff9e-4960-87be-12fc7080b7fc",
        "updated_at": "2026.05.25",
        "expires_at": "2026.06.19",
        "is_active": false
    },
    {
        "tg_id": 971026179,
        "created_at": "2026.02.13",
        "sub_uuid": "8a32c935-65f1-4a47-a5ed-8f4ca568214b",
        "sub_id": "8a32c935-65f1-4a47-a5ed-8f4ca568214b",
        "updated_at": "2026.06.21",
        "expires_at": "2026.06.14",
        "is_active": true
    },
    {
        "tg_id": 1274758064,
        "created_at": "2026.02.13",
        "sub_uuid": "5878d632-34ae-43e7-83e2-2f90f73ecc94",
        "sub_id": "5878d632-34ae-43e7-83e2-2f90f73ecc94",
        "updated_at": "2026.06.22",
        "expires_at": "2026.06.15",
        "is_active": true
    },
    {
        "tg_id": 1613122132,
        "created_at": "2026.03.30",
        "sub_uuid": "9335994c-7b16-481b-8c2c-38f2c7e0fe76",
        "sub_id": "9335994c-7b16-481b-8c2c-38f2c7e0fe76",
        "updated_at": "2026.03.30",
        "expires_at": "2026.06.30",
        "is_active": true
    },
    {
        "tg_id": 452396785,
        "created_at": "2026.02.14",
        "sub_uuid": "2137a8dd-c67c-45f2-af4b-3730986486a3",
        "sub_id": "2137a8dd-c67c-45f2-af4b-3730986486a3",
        "updated_at": "2026.06.01",
        "expires_at": "2026.07.01",
        "is_active": true
    },
    {
        "tg_id": 274351973,
        "created_at": "2026.04.29",
        "sub_uuid": "a196afb9-ca25-4c5e-9de0-44af17a31c28",
        "sub_id": "a196afb9-ca25-4c5e-9de0-44af17a31c28",
        "updated_at": "2026.06.01",
        "expires_at": "2026.07.01",
        "is_active": true
    },
    {
        "tg_id": 818058287,
        "created_at": "2026.02.13",
        "sub_uuid": "84cdfd4c-9686-4ad8-afa5-e80902e3a1d6",
        "sub_id": "84cdfd4c-9686-4ad8-afa5-e80902e3a1d6",
        "updated_at": "2026.06.02",
        "expires_at": "2026.07.02",
        "is_active": true
    },
    {
        "tg_id": 637562416,
        "created_at": "2026.02.13",
        "sub_uuid": "f32420f2-b0d6-4809-bf33-c2f6cf22a703",
        "sub_id": "f32420f2-b0d6-4809-bf33-c2f6cf22a703",
        "updated_at": "2026.06.02",
        "expires_at": "2026.07.02",
        "is_active": true
    },
    {
        "tg_id": 1416829680,
        "created_at": "2026.03.09",
        "sub_uuid": "1efc0317-283b-4d74-a137-da4fe9ac4dc3",
        "sub_id": "1efc0317-283b-4d74-a137-da4fe9ac4dc3",
        "updated_at": "2026.04.07",
        "expires_at": "2026.07.09",
        "is_active": true
    },
    {
        "tg_id": 429837912,
        "created_at": "2026.02.13",
        "sub_uuid": "0398e35e-8af7-4665-9238-8833ea74b42e",
        "sub_id": "0398e35e-8af7-4665-9238-8833ea74b42e",
        "updated_at": "2026.06.10",
        "expires_at": "2026.07.10",
        "is_active": true
    },
    {
        "tg_id": 810236533,
        "created_at": "2026.02.13",
        "sub_uuid": "4554673a-7a4b-496a-b82f-653a30bcdf62",
        "sub_id": "4554673a-7a4b-496a-b82f-653a30bcdf62",
        "updated_at": "2026.06.11",
        "expires_at": "2026.07.11",
        "is_active": true
    },
    {
        "tg_id": 8466857721,
        "created_at": "2026.03.07",
        "sub_uuid": "40d8f787-21a1-4977-9a3e-9c40875f3421",
        "sub_id": "40d8f787-21a1-4977-9a3e-9c40875f3421",
        "updated_at": "2026.04.12",
        "expires_at": "2026.07.11",
        "is_active": true
    },
    {
        "tg_id": 472017078,
        "created_at": "2026.04.12",
        "sub_uuid": "6ce41cfd-259a-4861-b88d-672dd5fd24bb",
        "sub_id": "6ce41cfd-259a-4861-b88d-672dd5fd24bb",
        "updated_at": "2026.05.10",
        "expires_at": "2026.07.11",
        "is_active": true
    },
    {
        "tg_id": 7652829277,
        "created_at": "2026.02.13",
        "sub_uuid": "0ee2b66c-2bca-4482-aa86-7da3cde1926b",
        "sub_id": "0ee2b66c-2bca-4482-aa86-7da3cde1926b",
        "updated_at": "2026.04.14",
        "expires_at": "2026.07.13",
        "is_active": true
    },
    {
        "tg_id": 1028860962,
        "created_at": "2026.03.11",
        "sub_uuid": "4248d939-d074-4c3e-8935-df923870ce18",
        "sub_id": "4248d939-d074-4c3e-8935-df923870ce18",
        "updated_at": "2026.04.13",
        "expires_at": "2026.07.14",
        "is_active": true
    },
    {
        "tg_id": 750676785,
        "created_at": "2026.06.15",
        "sub_uuid": "f2daf93e-6b01-4dfc-add7-38cc88fd3998",
        "sub_id": "f2daf93e-6b01-4dfc-add7-38cc88fd3998",
        "updated_at": "2026.06.15",
        "expires_at": "2026.07.15",
        "is_active": true
    },
    {
        "tg_id": 123123,
        "created_at": "2026.06.15",
        "sub_uuid": "50ee8c74-d4d6-4e06-af3d-bc7d2d8789d6",
        "sub_id": "50ee8c74-d4d6-4e06-af3d-bc7d2d8789d6",
        "updated_at": "2026.06.15",
        "expires_at": "2026.07.15",
        "is_active": true
    },
    {
        "tg_id": 457877560,
        "created_at": "2026.02.14",
        "sub_uuid": "81875618-b50d-42e4-a5e3-6e48e46eebfd",
        "sub_id": "81875618-b50d-42e4-a5e3-6e48e46eebfd",
        "updated_at": "2026.04.17",
        "expires_at": "2026.07.17",
        "is_active": true
    },
    {
        "tg_id": 746025774,
        "created_at": "2026.02.14",
        "sub_uuid": "4d9b94cf-4346-4d60-8f53-7a22687d2250",
        "sub_id": "4d9b94cf-4346-4d60-8f53-7a22687d2250",
        "updated_at": "2026.04.18",
        "expires_at": "2026.07.18",
        "is_active": true
    },
    {
        "tg_id": 1014336746,
        "created_at": "2026.02.23",
        "sub_uuid": "8a73a5cf-d449-4861-bce5-add3d4379c13",
        "sub_id": "8a73a5cf-d449-4861-bce5-add3d4379c13",
        "updated_at": "2026.06.23",
        "expires_at": "2026.07.23",
        "is_active": true
    },
    {
        "tg_id": 925776974,
        "created_at": "2026.03.28",
        "sub_uuid": "46a5737f-9b1f-4553-94f4-d8cd41dada6b",
        "sub_id": "46a5737f-9b1f-4553-94f4-d8cd41dada6b",
        "updated_at": "2026.04.28",
        "expires_at": "2026.07.24",
        "is_active": true
    },
    {
        "tg_id": 936086605,
        "created_at": "2026.03.26",
        "sub_uuid": "31d68a8d-4a5d-4135-bac7-01956668416a",
        "sub_id": "31d68a8d-4a5d-4135-bac7-01956668416a",
        "updated_at": "2026.04.26",
        "expires_at": "2026.07.26",
        "is_active": true
    },
    {
        "tg_id": 5264447275,
        "created_at": "2026.02.13",
        "sub_uuid": "91c01497-e3d9-4afa-936d-b807f81a5674",
        "sub_id": "91c01497-e3d9-4afa-936d-b807f81a5674",
        "updated_at": "2026.05.07",
        "expires_at": "2026.08.08",
        "is_active": true
    },
    {
        "tg_id": 720723901,
        "created_at": "2026.06.01",
        "sub_uuid": "b0479fa3-5195-4c16-a3a5-51e341bfa6b4",
        "sub_id": "b0479fa3-5195-4c16-a3a5-51e341bfa6b4",
        "updated_at": "2026.06.10",
        "expires_at": "2026.08.09",
        "is_active": true
    },
    {
        "tg_id": 6351678193,
        "created_at": "2026.02.13",
        "sub_uuid": "21b22371-0c04-4a88-bb59-5ed1f9e34593",
        "sub_id": "21b22371-0c04-4a88-bb59-5ed1f9e34593",
        "updated_at": "2026.04.13",
        "expires_at": "2026.08.13",
        "is_active": true
    },
    {
        "tg_id": 7318568327,
        "created_at": "2026.03.16",
        "sub_uuid": "afb6d500-2202-46fc-b476-709c4a0f497e",
        "sub_id": "afb6d500-2202-46fc-b476-709c4a0f497e",
        "updated_at": "2026.05.14",
        "expires_at": "2026.08.14",
        "is_active": true
    },
    {
        "tg_id": 435785510,
        "created_at": "2026.03.24",
        "sub_uuid": "926d6ae4-3083-49ec-a320-ea9ca08743ea",
        "sub_id": "926d6ae4-3083-49ec-a320-ea9ca08743ea",
        "updated_at": "2026.05.27",
        "expires_at": "2026.08.14",
        "is_active": true
    },
    {
        "tg_id": 724207797,
        "created_at": "2026.04.15",
        "sub_uuid": "a57e563d-2a60-436d-8c22-8013683fa66a",
        "sub_id": "a57e563d-2a60-436d-8c22-8013683fa66a",
        "updated_at": "2026.05.14",
        "expires_at": "2026.08.15",
        "is_active": true
    },
    {
        "tg_id": 592235434,
        "created_at": "2026.02.13",
        "sub_uuid": "c3906645-ce99-4a72-b830-f7fc1891b47b",
        "sub_id": "c3906645-ce99-4a72-b830-f7fc1891b47b",
        "updated_at": "2026.05.27",
        "expires_at": "2026.08.27",
        "is_active": true
    },
    {
        "tg_id": 934848093,
        "created_at": "2026.05.28",
        "sub_uuid": "ec398d39-232f-4328-a62b-d5b77634a12c",
        "sub_id": "ec398d39-232f-4328-a62b-d5b77634a12c",
        "updated_at": "2026.05.28",
        "expires_at": "2026.08.28",
        "is_active": true
    },
    {
        "tg_id": 799713552,
        "created_at": "2026.03.08",
        "sub_uuid": "b6830798-cf00-44dd-a57f-8ae4a1425b20",
        "sub_id": "b6830798-cf00-44dd-a57f-8ae4a1425b20",
        "updated_at": "2026.06.18",
        "expires_at": "2026.09.10",
        "is_active": true
    },
    {
        "tg_id": 1020548756,
        "created_at": "2026.02.13",
        "sub_uuid": "5ce21c4f-b3d7-4b52-a991-f4b80a61b384",
        "sub_id": "5ce21c4f-b3d7-4b52-a991-f4b80a61b384",
        "updated_at": "2026.06.10",
        "expires_at": "2026.09.11",
        "is_active": true
    },
    {
        "tg_id": 1660964378,
        "created_at": "2026.02.13",
        "sub_uuid": "769b7cce-af36-4b9c-86df-d41eaeaf8b28",
        "sub_id": "769b7cce-af36-4b9c-86df-d41eaeaf8b28",
        "updated_at": "2026.06.12",
        "expires_at": "2026.09.12",
        "is_active": true
    },
    {
        "tg_id": 5227119591,
        "created_at": "2026.04.15",
        "sub_uuid": "b79e173b-0264-438a-bfbe-596cce8434c5",
        "sub_id": "b79e173b-0264-438a-bfbe-596cce8434c5",
        "updated_at": "2026.05.16",
        "expires_at": "2026.09.15",
        "is_active": true
    },
    {
        "tg_id": 1072944370,
        "created_at": "2026.02.13",
        "sub_uuid": "7113bf87-4709-40be-a6b0-a10accd4be0c",
        "sub_id": "7113bf87-4709-40be-a6b0-a10accd4be0c",
        "updated_at": "2026.02.27",
        "expires_at": "2026.09.17",
        "is_active": true
    },
    {
        "tg_id": 289877248,
        "created_at": "2026.02.13",
        "sub_uuid": "1c0f1234-5ed6-48da-ace0-b844979f242b",
        "sub_id": "1c0f1234-5ed6-48da-ace0-b844979f242b",
        "updated_at": "2026.04.29",
        "expires_at": "2026.09.22",
        "is_active": true
    },
    {
        "tg_id": 1093341318,
        "created_at": "2026.02.21",
        "sub_uuid": "db3c7547-ff85-4d09-acbf-e6abe594a3cd",
        "sub_id": "db3c7547-ff85-4d09-acbf-e6abe594a3cd",
        "updated_at": "2026.06.23",
        "expires_at": "2026.09.23",
        "is_active": true
    },
    {
        "tg_id": 856041799,
        "created_at": "2026.02.13",
        "sub_uuid": "7e1e57b7-1d04-49af-adab-5be10b427ad9",
        "sub_id": "7e1e57b7-1d04-49af-adab-5be10b427ad9",
        "updated_at": "2026.06.24",
        "expires_at": "2026.11.08",
        "is_active": true
    },
    {
        "tg_id": 1034884334,
        "created_at": "2026.02.16",
        "sub_uuid": "dd81f40b-5f35-4cd6-82bd-8e3f4b325a9b",
        "sub_id": "dd81f40b-5f35-4cd6-82bd-8e3f4b325a9b",
        "updated_at": "2026.06.05",
        "expires_at": "2026.12.11",
        "is_active": true
    },
    {
        "tg_id": 1876633008,
        "created_at": "2026.02.13",
        "sub_uuid": "055364b1-c4e6-4649-ade4-9e704496e206",
        "sub_id": "055364b1-c4e6-4649-ade4-9e704496e206",
        "updated_at": "2026.06.12",
        "expires_at": "2027.01.09",
        "is_active": true
    },
    {
        "tg_id": 706580215,
        "created_at": "2026.02.13",
        "sub_uuid": "b229d500-23a1-49f9-bd45-12552d2bfd9c",
        "sub_id": "b229d500-23a1-49f9-bd45-12552d2bfd9c",
        "updated_at": "2026.06.24",
        "expires_at": "2027.03.25",
        "is_active": true
    },
    {
        "tg_id": 967673122,
        "created_at": "2026.02.15",
        "sub_uuid": "25c2237d-0ec1-498f-a696-e1f9a3a6dcf1",
        "sub_id": "25c2237d-0ec1-498f-a696-e1f9a3a6dcf1",
        "updated_at": "2026.03.30",
        "expires_at": "2027.04.12",
        "is_active": true
    }
]

servers = [
{
    "name": "Russia 1",
    "api_token": "pHlXJEQv0zWor2mR44nDH2WF7z4g1g3d6fHsCmIhrfYuEPCt",
    "url": "https://subs.shifrovichok.ru:3214/HdzMfcvv7NzyvmQbQ2"
},
{
    "name": "Russia 2",
    "api_token": "uMiruBqe1Enl8AhcAd5CMcBupLYuz6zoKwv5r5z7RYp7TePf",
    "url": "https://212.22.82.229:49869/sK9oib2kbmHXARhLbc"
},
{
    "name": "Germany",
    "api_token": "SSdmIXjWO0adq7hPJHFPXzyCna9nRhjoRFDWtMS1AlqpZYz3",
    "url": "https://germ.shifrovichok.ru:56849/JlKMG2T0Tb8lX0Jres"
},
{
    "name": "Netherlands",
    "api_token": "E4R0oVwaorJQjgE1FsuXOtJ5zH8gaqpj0zmTYYDpZ8Hz64yz",
    "url": "https://89.125.17.215:8932/imVMKUFTcRSbroXBp7"
},
{
    "name": "Finland 1",
    "api_token": "NcqycBhKTMawMDTQblFl3xebI43rIBBnFhkAhC6g1FStg2Jc",
    "url": "https://91.108.239.36:18873/3LuQNMvXzvBnbVTvk3"
},
{
    "name": "Finland 2",
    "api_token": "GvchVIWsfRkBjzuAdzmuQFURSRhSrgjdebT5R2y8U9bnF26h",
    "url": "https://150.251.152.18:14382/b2YtzWo7JoDtezFsAO"
},
{
    "name": "Russia LTE VK",
    "api_token": "LFtRCmYTclzilXKGw4PMogvH8Ng7e6N2ysJcafeQ1nnCmtyc",
    "url": "https://90.156.218.168:6384/6pzIV9fzUUA8mGCgOx"
}]

async def get_client(server: dict) -> XUIServerClient:
    print(f"amount of clients: {len(subs)}")
    client = XUIServerClient(name=server["server_name"], login=server["login"], password=server["password"],
                             url=f"https://{server["domain"]}:{server["port"]}/{server["route"]}",
                             inbound_ids=server["inbound_ids"])

    print(f"{client.name} - staring work")
    return client

async def empty_inbound(client: XUIServerClient):

    for sub in subs:
        await client.delete_subscription(sub["sub_id"])
        # await client.delete_everything()



async def fullfill_inbound(client: XUIServerClient):
    print(f"amount of clients: {len(subs)}")

    for sub in subs:
        try:
            subscription = await client.create_subscription(uid = sub["sub_id"], sub_id = sub["sub_id"],
                                     expires_at = datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d"),
                                     user_tg_id = sub["tg_id"])
            print(subscription)
        except Exception as e:
            print(f"subsciption: {sub["tg_id"]} - {sub["sub_id"]} create failed")
            print(e)
    print("updating inbounds finished")

async def disable_unactive_subs(client: XUIServerClient):
    print(f"amount of clients: {len(subs)}")

    for sub in subs:
        sub_expiry = datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d")

        if datetime.datetime.now() > sub_expiry:
            print(f"{datetime.datetime.now()} ? {sub_expiry}")
            await client.disable_subscription(sub["sub_id"])

async def remove_non_existing_sub_keys(client: XUIServerClient):

    print(f"amount of clients: {len(subs)}")
    # client.
    # for sub in subs:

# Добавлять в XUIServerClient при необходимости
# async def delete_everything(self):
#     for inboundId in self.inbound_ids:
#         inbound = await self._get_inbound(inboundId)
#         for client in inbound["clients"]:
#             if client["subId"] == 'test' or client["subId"] == 'est':
#                 continue
#             await self.delete_subscription(client["id"])

async def update_dates(client: XUIServerClient):
    print(f"amount of clients: {len(subs)}")
    for sub in subs:
        subscription = await client.renew_subscription(subscription_id=sub["sub_id"], expires_at=datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d"))

        print(subscription)

        # print(sub["expires_at"], datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d"))

async def main():
    # for server in servers:
    # client = await get_client(servers[6])
    # await empty_inbound(client)
    # await fullfill_inbound(client)
    # await update_dates(client)
    # await disable_unactive_subs(client)

    single_server_conf = servers[5]
    serv = XUIServerClient(name=single_server_conf["name"], url=single_server_conf["url"], bearer=single_server_conf["api_token"])
    # await serv.get_server_info()
    for s in servers:
        server = XUIServerClient(name=s["name"], url=s["url"], bearer=s["api_token"])
        print(server.name)
        if server.name != "Russia LTE VK":
            continue
        inbounds = await server._get_inbounds()
        print(inbounds)

        clients=await server.get_clients()


        alphabet = string.ascii_letters + string.digits

        for client in clients:
            subscription = Subscription(
                created_at=client["createdAt"],
                expiryTime=client["expiryTime"],
                id=client["id"],
                password= ''.join(secrets.choice(alphabet) for _ in range(20)),
                auth= ''.join(secrets.choice(alphabet) for _ in range(20)),
                limitIp=client["limitIp"],
                reset=client["reset"],
                subId=client["subId"],
                tgId=client["tgId"],
                email=client["email"],
                enable=client["enable"],
                flow=client["flow"],
                totalGB=client["totalGB"],
                updated_at=client["updatedAt"],
                comment=client["comment"]
            )
            password = ''.join(secrets.choice(alphabet) for _ in range(20))
            auth = ''.join(secrets.choice(alphabet) for _ in range(20))

            client.pop("id")
            client["password"] = password
            client["auth"]= auth
            try:

                # response = await server.update_subscription(
                #     client=subscription, url=f"/panel/api/clients/update/{subscription.email}",
                #     payload=client
                # )
                response = await server.create_subscription(client=subscription, url=f"/panel/api/clients/{subscription.email}/attach",
                                                            payload={"inboundIds": inbounds})
                # print(response)
            except Exception as e:
                print(e)


    #   if server.name == "Russia LTE VK":
    #
    # print(await server.get_subscription("f162f213-a718-4e97-a209-64e3ebd663c0"))
    #     print(await server.delete_subscription(uid="test2"))
    #   print(await server.create_subscription(
    #     uid="test2",
    #     sub_id="test2", plan=SubscriptionPeriod.MONTH_1,
    #     user_tg_id=987213
    #    )
    #   )
    # ["f162f213-a718-4e97-a209-64e3ebd663c0", "49a68777-ca12-4e73-b518-7643a620dd6c", ]
    # for sub in subs:
    #   expiry = datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d")
    #   print(await server.create_subscription(uid=sub["sub_id"], sub_id=sub["sub_id"], expires_at=expiry,
    #                                        user_tg_id=int(sub["tg_id"])
    #                                        ))
    #     if datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d")<datetime.datetime.now():
    #         print(await serv.get_subscription("84cdfd4c-9686-4ad8-afa5-e80902e3a1d6"))
    #         #     uid=sub["sub_id"], sub_id=sub["sub_id"], expires_at=datetime.datetime.strptime(sub["expires_at"], "%Y.%m.%d"),
    #         #     user_tg_id=sub["tg_id"]
    #         # ))

    pass

if __name__ == "__main__":
    asyncio.run(main())

