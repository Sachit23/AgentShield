import test from "node:test";
import assert from "node:assert/strict";
import {describe, failure} from "../frontend/assets/ui.js";

test("a positive advisory is never permission", () => {
  const values = describe({status:"REVIEW", reason:"review required", advisory:"ALLOW"});
  assert.equal(values.label, "Review required");
  assert.equal(values.guard, "Advisory: ALLOW");
  assert.throws(() => describe({status:"ALLOW",reason:"bad"}));
});
test("missing IDs have actionable messages", () => {
  const values = describe({status:"STOP", reason:"clarification requested",
    proposal:{tool:"clarify",arguments:{missing_field:"order_id"}}});
  assert.match(values.reason,/order id/);
  assert.match(values.guard,/Skipped/);
});
test("explain early blocks and invalid guard responses", () => {
  const blocked = reason => describe({status:"BLOCK", reason});
  assert.equal(blocked("invalid proposal JSON").validation,"Proposal rejected.");
  assert.match(blocked("guard rejected or invalid").reason,/invalid response/);
});
test("honor advertised backpressure", () => {
  const response = new Response(null,{status:503,headers:{"Retry-After":"3"}});
  assert.match(failure(response),/3 seconds/);
});
