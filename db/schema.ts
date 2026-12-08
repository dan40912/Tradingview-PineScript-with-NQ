import { sqliteTable, integer, text } from 'drizzle-orm/sqlite-core';
export const contest = sqliteTable('contest_state', {
  id: integer('id').primaryKey(),
  revision: integer('revision').notNull().default(0),
  data: text('data').notNull(),
});
export const archives = sqliteTable('round_archives', {
  id: text('id').primaryKey(),
  data: text('data').notNull(),
});
