import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { readGlb, inspect, coverage } from "../scripts/check-mascots.mjs";

const glb = readFileSync(new URL("../e2e/fixtures/models/RobotExpressive.glb", import.meta.url));

test("reads a real rigged GLB (CC0 test model)", () => {
  const info = inspect(readGlb(glb));
  assert.ok(info.tris > 1000);
  assert.ok(info.skins >= 1);
  assert.ok(info.clips.includes("Idle") && info.clips.includes("Wave"));
});

test("maps clips onto required companion states", () => {
  const cov = coverage(inspect(readGlb(glb)).clips, "rahii");
  assert.equal(cov.idle, "Idle");
  assert.equal(cov.wave, "Wave");
  assert.equal(cov.walk, "Walking");
  assert.equal(cov.fly, null); // the robot cannot fly: reported missing, not faked
});

test("rejects a non-GLB file", () => {
  assert.throws(() => readGlb(Buffer.from("not a glb at all....")), /bad magic/);
});

test("matches whole words, not substrings", () => {
  const cov = coverage(["Armature|Chop_End", "Armature|Jump_Start", "Armature|Disappointed"], "panda");
  assert.equal(cov.jump, "Armature|Jump_Start");
  assert.equal(cov.disappointed, "Armature|Disappointed");
});
