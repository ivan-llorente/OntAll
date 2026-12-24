-- depends: 0042.where-it-broke

-- pg_dump writes its copies without a search path, so a function that a column needs has to say where the other one is. It does the same as before.
create or replace function card_words(id text, body jsonb) returns tsvector language sql immutable parallel safe as $$      -- the texts that people read, and the id
  select setweight(to_tsvector('english', id || ' ' || replace(id, '-', ' ')) || to_tsvector('english', public.card_texts(body, 'name')), 'A')
      || setweight(to_tsvector('english', public.card_texts(body, 'questions covers')), 'B')
      || setweight(to_tsvector('english', public.card_texts(body, 'description definition answer terms means say internal when steps never_promise rule if_fails effect say_if_not signal does_not_count say_first')), 'C')
$$;
