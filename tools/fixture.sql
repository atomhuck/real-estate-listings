insert into building(id,name_text,price,pub_date,address_text,layout_text,builder,img)
select i,'Тестовый ЖК '||i,((i-1)/2)*1000, timestamptz '2026-01-01 09:00:00+00','45, 39','Студия','Тест','images/fixture.png' from generate_series(1,25) i on conflict do nothing;
insert into layout(id,building_id,rooms,total_area,price) values(1,1,0,23,'от 1500000') on conflict do nothing;
insert into building_description(id,building_id,area_text,floors,type_of_house_text,description,parking_status_text) values(1,1,'125','8','Кирпич','Учебное описание','Есть') on conflict do nothing;
select setval(pg_get_serial_sequence('building','id'),max(id)) from building;
select setval(pg_get_serial_sequence('layout','id'),max(id)) from layout;
select setval(pg_get_serial_sequence('building_description','id'),max(id)) from building_description;
