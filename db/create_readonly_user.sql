-- The agent connects with this user. It can only read the olist database,
-- so even a bad query cannot change or delete data.
-- Change the password, then put the same one in your .env file.

CREATE USER IF NOT EXISTS 'agent_readonly'@'localhost' IDENTIFIED BY 'change_me';
GRANT SELECT, SHOW VIEW ON olist.* TO 'agent_readonly'@'localhost';
FLUSH PRIVILEGES;
