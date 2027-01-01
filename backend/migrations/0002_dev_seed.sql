-- LOCAL DEVELOPMENT SEED ONLY — DO NOT RUN IN PRODUCTION
-- Contains zero real bank card numbers or production secrets.

INSERT INTO dance_styles (id, title_en, title_fa, description_fa, sort_order, is_active)
VALUES
    ('10000000-0000-4000-8000-000000000001', 'Bachata', 'باچاتا', 'آموزش گام‌به‌گام باچاتا از پایه تا پیشرفته', 1, TRUE),
    ('10000000-0000-4000-8000-000000000002', 'Salsa', 'سالسا', 'ریتم، چرخش و هماهنگی در سالسا', 2, TRUE),
    ('10000000-0000-4000-8000-000000000003', 'Tango', 'تانگو', 'تانگوی کلاسیک و مدرن', 3, TRUE)
ON CONFLICT (id) DO NOTHING;

INSERT INTO app_settings (key, value_json)
VALUES
    ('bank_card', '{"card_number":"0000000000000000","card_holder":"REPLACE_IN_ADMIN_PANEL","payment_note":"کد سفارش را در توضیحات انتقال بنویسید."}'::jsonb)
ON CONFLICT (key) DO NOTHING;
