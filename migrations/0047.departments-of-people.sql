-- depends: 0046.disagreements

-- The department that each person belongs to. The roles of its card say what reaches them. It gives no permission to sign: those stay in `permission`
alter table person add column department text;

-- It is changed as a permission is: whoever gives access asks, and whoever is responsible for that person decides
alter table access_request add column department text;      -- of a move: where to. Empty: to none
alter table access_request drop constraint access_request_what_check;
alter table access_request add constraint access_request_what_check check (what in ('give', 'cover', 'reduce', 'remove', 'resume', 'move'));
alter table access_request add check (department is null or what = 'move');
