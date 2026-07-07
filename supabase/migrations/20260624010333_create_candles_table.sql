create table if not exists candles (
  symbol text not null,
  timeframe text not null,
  open_time bigint not null,
  close_time bigint not null,
  open double precision not null,
  high double precision not null,
  low double precision not null,
  close double precision not null,
  volume_tick bigint not null default 0,
  is_closed boolean not null default true,
  primary key (symbol, timeframe, open_time)
);

create index if not exists idx_candles_lookup
on candles (symbol, timeframe, open_time);

alter table candles enable row level security;

create policy "allow anon read candles"
on candles
for select
to anon
using (true);
