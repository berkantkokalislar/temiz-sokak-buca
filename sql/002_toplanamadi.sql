-- TSB-31: ekip "Toplanamadı" derse sebebi, notu ve zamanı olayda saklanır.
-- Olay açık kalır (durum = 'acik'). Var olan veriyi değiştirmez, iki kez çalıştırmak zararsızdır.
-- Supabase SQL Editor'de PR birleşmeden ÖNCE çalıştırılır.

begin;

alter table olaylar add column if not exists toplanamama_sebebi text;
alter table olaylar add column if not exists toplanamama_notu   text;
alter table olaylar add column if not exists toplanamama_zamani timestamptz;

commit;

-- Kontrol: 3 satır dönmeli
select column_name, data_type
from information_schema.columns
where table_name = 'olaylar' and column_name like 'toplanamama%';
