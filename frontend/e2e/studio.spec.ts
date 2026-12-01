import { expect, test } from '@playwright/test';

test('shows demo dialogue, expression, mock execution and correction', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('API online')).toBeVisible();
  await expect(page.getByText('DETERMINISTIC DEMO', { exact: true })).toBeVisible();
  await expect(page.locator('canvas')).toBeVisible();
  const field = page.getByRole('textbox', { name: 'Your message' });
  const reply = page.getByRole('log', { name: 'Conversation transcript' });
  const telemetry = page.getByRole('region', { name: 'Latest interaction metrics' });

  await field.fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(reply.getByText(/wonderful news/)).toBeVisible();
  await expect(page.getByText('JOY_01', { exact: true })).toBeVisible();
  await expect(telemetry.getByText('joy', { exact: true })).toBeVisible();
  await expect(telemetry.getByText('executed', { exact: true })).toBeVisible();
  await expect(telemetry.getByText(/\d+\.\d ms/)).toBeVisible();

  await field.fill('I failed my exam.');
  await field.press('Enter');
  await expect(reply.getByText(/sounds disappointing/)).toBeVisible();
  await expect(page.getByText('CONCERN_01', { exact: true })).toBeVisible();
  await expect(telemetry.getByText('sadness', { exact: true })).toBeVisible();

  await field.fill("Actually, I’m relieved!");
  await field.press('Enter');
  await expect(reply.getByText(/glad you feel relieved/)).toBeVisible();
  await expect(telemetry.getByText('sadness → joy')).toBeVisible();
});
