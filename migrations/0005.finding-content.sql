-- depends: 0004.people

-- So that the console can list and search the cards as written, however many there are.

create function card_texts(body jsonb, fields text) returns jsonb language sql immutable parallel safe as $$     -- what those fields say, in every market
  select coalesce(jsonb_agg(f.value), '[]') from (select body as part union all select value from jsonb_each(coalesce(body->'by_market', '{}'))) p, jsonb_each(p.part) f
  where f.key = any(string_to_array(fields, ' '))
$$;

create function card_words(id text, body jsonb) returns tsvector language sql immutable parallel safe as $$      -- the texts that people read, and the id
  select setweight(to_tsvector('english', id || ' ' || replace(id, '-', ' ')) || to_tsvector('english', card_texts(body, 'name')), 'A')
      || setweight(to_tsvector('english', card_texts(body, 'questions covers')), 'B')
      || setweight(to_tsvector('english', card_texts(body, 'description definition answer terms means say internal when steps never_promise rule if_fails effect say_if_not signal does_not_count say_first')), 'C')
$$;

alter table source_card
  add column topic text generated always as (case when kind = 'article' then coalesce(body->>'topic', body->'concepts'->>0) end) stored,     -- a small company without topics gets one for each concept
  add column words tsvector generated always as (card_words(id, body)) stored;
create index source_card_by_department on source_card (release, kind, department, position);
create index source_card_by_topic on source_card (release, topic, position) where kind = 'article';
create index source_card_words on source_card using gin (words);
