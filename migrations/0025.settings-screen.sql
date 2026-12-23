-- depends: 0024.proposals

-- What the screen of the settings adds: why a change was rejected, for whoever asked for it. The tables are in 0006.
alter table setting_request add column why_not text not null default '';
