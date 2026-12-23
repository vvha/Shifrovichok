-- Проверка связей. Запустите до и после `alembic upgrade head` и сравните вывод: он должен совпасть.
-- psql "<строка подключения>" -f scripts/check_links.sql > before.txt   (только читает базу)
SELECT 'clients' AS what, count(*), md5(coalesce(string_agg(concat_ws(':', id, tg_id, to_jsonb(c)->>'referrer_id'), ',' ORDER BY id), '')) FROM clients c
UNION ALL
SELECT 'subscriptions', count(*), md5(coalesce(string_agg(concat_ws(':', id, uid, sub_id), ',' ORDER BY id), '')) FROM vpn_subscriptions
UNION ALL
SELECT 'payments', count(*), md5(coalesce(string_agg(concat_ws(':', id, client_id, transaction_id), ',' ORDER BY id), '')) FROM payments;

-- Должно быть пусто: несколько подписок у одного клиента мешают работе
SELECT uid AS client_with_several_subscriptions, count(*) FROM vpn_subscriptions GROUP BY uid HAVING count(*) > 1;
