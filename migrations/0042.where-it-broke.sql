-- depends: 0041.access

-- Two causes more for a failure: a rule that decided what it should not, and a link that is missing between a topic and its pieces.
alter table failure drop constraint failure_cause_check;
alter table failure add constraint failure_cause_check check (cause in ('missing', 'topic', 'card', 'country', 'links', 'rule', 'assistant', 'unknown'));
