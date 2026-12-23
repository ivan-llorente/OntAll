-- depends: 0006.settings

-- How long the customer waited in each test, to compare models. Empty in the runs from before.
alter table experiment_result add column seconds double precision;
