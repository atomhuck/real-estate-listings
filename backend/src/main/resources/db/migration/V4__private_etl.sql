create table legacy_access_archive(table_name text not null,source_id bigint not null,record jsonb not null,primary key(table_name,source_id));
revoke all on legacy_access_archive from estate_app;
revoke all on import_batch from estate_app;grant select on import_batch to estate_app;
