#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {grade} from './grade_content.mjs';

export const policy = Object.freeze({
  version: 'musp-composite-v2',
  content_policy: 'official_typed_exact',
  content_weight: 0.9,
  website_weight: 0.1,
  website_protocol: 'musp-site-v1',
});

export function gradeComposite(answers, websiteReview, model) {
  const knowledge = grade(answers, policy.content_policy);
  if (websiteReview.website_protocol !== policy.website_protocol) {
    throw new Error('Expected the frozen musp-site-v1 website review');
  }
  const rows = websiteReview.models.filter(row => row.model === model);
  if (rows.length !== 1) throw new Error('Expected one website review for the specified model');
  const website = rows[0];
  if (!Number.isInteger(website.website_passed) || website.website_passed < 0 ||
      website.website_passed > 20 || website.website_passed * 5 !== website.website_score) {
    throw new Error('Invalid 20-item website grade');
  }
  const contentContribution = knowledge.score * policy.content_weight;
  const websiteContribution = website.website_score * policy.website_weight;
  return {
    ...policy, model, knowledge_score: knowledge.score, knowledge_passed: knowledge.passed,
    content_contribution: contentContribution, website_score: website.website_score,
    website_contribution: websiteContribution, score: contentContribution + websiteContribution,
    maximum: 100, new_model_calls: 0,
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [answers, websiteReview, model] = process.argv.slice(2);
  if (!answers || !websiteReview || !model) {
    console.error('Usage: node grade_composite.mjs answers.json website-results.json model');
    process.exit(2);
  }
  const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
  console.log(JSON.stringify(gradeComposite(read(answers), read(websiteReview), model), null, 2));
}
