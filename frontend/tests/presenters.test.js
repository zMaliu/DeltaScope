const test = require("node:test");
const assert = require("node:assert/strict");

const { postCard, resourceCard, columns, matches } = require("../miniprogram/presenters/feed");
const { timestamp, formatDate } = require("../miniprogram/utils/date");

test("feed presenters keep card view models stable", () => {
  const card = postCard(
    { id: 1, author_id: 9, title: "极限问题", content: "如何证明", channel: "qa", reply_count: 2 },
    0
  );
  assert.equal(card.id, "post-1");
  assert.equal(card.author, "同学 9");
  assert.equal(card.meta, "2 讨论");
  assert.equal(card.cover, "/assets/covers/curves.png");
  const sample = postCard({ id: 2, author_id: null, title: "示例", content: "内容", channel: "share" }, 1);
  assert.equal(sample.author, "观微元");
  assert.equal(sample.meta, "示例内容");
  const resource = resourceCard({ id: 3, title: "资料", summary: "摘要", status: "planning" }, 0);
  assert.equal(resource.meta, "筹备中");
  assert.equal(resource.tall, true);
  assert.equal(matches(card, "极限"), true);
  assert.equal(matches(card, "不存在"), false);
  const grid = columns([card, resource]);
  assert.equal(grid[0].length + grid[1].length, 2);
});

test("date utility parses GMT and formatted dates", () => {
  const gmt = "Wed, 23 Dec 2026 23:59:00 GMT";
  assert.equal(timestamp(gmt), Date.UTC(2026, 11, 23, 23, 59, 0));
  assert.equal(formatDate("2026-12-23 23:59:00"), "2026.12.23");
  assert.equal(Number.isNaN(timestamp("not-a-date")), true);
});
