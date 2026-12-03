#!/usr/bin/env node
// Run the existing expert-music grader and break out the two source datasets.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [evaluator, submission] = process.argv.slice(2);
if (!evaluator || !submission) {
  throw new Error('Pass the existing evaluator directory and the submitted answers.json');
}
const { grade } = await import(pathToFileURL(path.resolve(evaluator, 'grade_content.mjs')));
const key = JSON.parse(fs.readFileSync(path.join(evaluator, 'answer-key.json'), 'utf8'));
const datasets = new Map(key.items.map(item => [item.question_id, item.source_dataset]));
const report = grade(JSON.parse(fs.readFileSync(submission, 'utf8')));
const byDataset = {};
for (const row of report.rows) {
  const dataset = datasets.get(row.question_id);
  const component = byDataset[dataset] ??= { items: 0, passed: 0, points: 0, maximum: 0 };
  component.items++;
  component.passed += Number(row.passed);
  component.points += row.points;
  component.maximum += 5;
}
// Only report aggregate scores here. The detailed grade contains the organizer's answer key.
console.log(JSON.stringify({ score: report.score, maximum: report.maximum, byDataset }, null, 2));
