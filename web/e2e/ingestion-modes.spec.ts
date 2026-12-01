import { expect, test } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PDF_FIXTURE = path.join(__dirname, 'fixtures', 'sample-cotton-tee.pdf');

const DEMO_UNSUPPORTED_MSG =
  'Demo mode cannot read PDFs, photos or web pages. Start the API to use this.';

test.describe('Ingestion modes and provenance viewer (demo mode)', () => {
  test('keyboard tab switching, honest demo refusals for PDF/photo/URL, and text file upload', async ({
    page,
  }) => {
    await page.goto('/');

    // Keyboard navigation across the 3 mode tabs
    const pasteTab = page.getByTestId('mode-text');
    const fileTab = page.getByTestId('mode-file');
    const urlTab = page.getByTestId('mode-url');

    await pasteTab.focus();
    await expect(pasteTab).toHaveAttribute('aria-selected', 'true');
    await page.keyboard.press('ArrowRight');
    await expect(fileTab).toBeFocused();
    await expect(fileTab).toHaveAttribute('aria-selected', 'true');
    const fileHelper = page.getByTestId('file-mode-helper');
    await expect(fileHelper).toContainText('PDFs with a selectable text layer are supported.');
    await expect(fileHelper).toContainText('Scanned PDF OCR is experimental and optional, and may fail or miss text.');
    await expect(fileHelper).toContainText(
      'Fibre content, weight, value and origin cannot be read from a photo'
    );
    await expect(fileHelper).not.toContainText('95%');

    // Inline Paste text fallback button switches to Paste text tab
    await page.getByTestId('fallback-paste-text-button').click();
    await expect(pasteTab).toHaveAttribute('aria-selected', 'true');
    await fileTab.click();
    await expect(fileTab).toHaveAttribute('aria-selected', 'true');

    // PDF upload in demo mode returns honest refusal and offers Paste text fallback
    await page.locator('#case-file').setInputFiles(PDF_FIXTURE);
    await expect(page.getByTestId('selected-file-summary')).toContainText('sample-cotton-tee.pdf');
    await page.getByRole('button', { name: 'Classify', exact: true }).click();
    await expect(page.getByTestId('new-case-error')).toContainText(DEMO_UNSUPPORTED_MSG);
    await expect(page.getByTestId('error-fallback-paste-text')).toBeVisible();
    await page.getByTestId('error-fallback-paste-text').click();
    await expect(pasteTab).toHaveAttribute('aria-selected', 'true');
    await fileTab.click();

    // Photo upload in demo mode returns honest refusal
    const tinyPng = Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
      'base64'
    );
    await page.locator('#case-file').setInputFiles({
      name: 'garment-front.png',
      mimeType: 'image/png',
      buffer: tinyPng,
    });
    await page.getByRole('button', { name: 'Classify', exact: true }).click();
    await expect(page.getByTestId('new-case-error')).toContainText(DEMO_UNSUPPORTED_MSG);

    // Switch to Product URL via ArrowRight -> demo mode refuses honestly
    await fileTab.focus();
    await page.keyboard.press('ArrowRight');
    await expect(urlTab).toBeFocused();
    await expect(urlTab).toHaveAttribute('aria-selected', 'true');
    await page.locator('#case-url').fill('https://supplier.example/products/tee');
    await page.getByRole('button', { name: 'Classify', exact: true }).click();
    await expect(page.getByTestId('new-case-error')).toContainText(DEMO_UNSUPPORTED_MSG);

    // Switch back to Upload file and upload a UTF-8 .txt file -> succeeds
    await fileTab.click();
    await page.locator('#case-file').setInputFiles({
      name: 'uploaded_tee.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from(
        "Men's crew-neck T-shirt, single jersey knit, 100% cotton, USD 12.00.",
        'utf8'
      ),
    });
    await page.getByRole('button', { name: 'Classify', exact: true }).click();
    await expect(page.getByTestId('doc-origin-label')).toContainText('Uploaded text file');
  });

  test('SourceDocumentViewer renders PDF & photo provenance segments, limitations, and preserves fact offsets', async ({
    page,
  }) => {
    await page.goto('/');

    // Inject a realistic photo+PDF provenance case into mockStore in browser memory
    await page.evaluate(async () => {
      // @ts-expect-error Vite serves source modules in dev mode.
      const { mockStore } = await import('/src/mocks/mockStore.ts');
      const photoText =
        'Navy crew-neck pullover garment with ribbed cuffs.\nSIZE L MADE IN VIETNAM\nFibre composition and GSM weight are not visible in this photo.';
      const seg1End = 'Navy crew-neck pullover garment with ribbed cuffs.\n'.length;
      const seg2End = seg1End + 'SIZE L MADE IN VIETNAM\n'.length;

      const bundle = mockStore.cases.get('case_example_1');
      if (!bundle) return;
      bundle.documents = [
        {
          doc_id: 'doc_photo_1',
          kind: 'photo',
          filename: 'garment_front.jpg',
          sha256: 'abc123',
          received_at: '2026-11-29T12:00:00Z',
          text: photoText,
          trusted: false,
          origin: 'image_observation',
          media_type: 'image/jpeg',
          has_original: true,
          derivation: {
            method: 'provider_vision',
            provider: 'gemini',
            model: 'gemini-2.5-flash',
            at: '2026-11-29T12:00:00Z',
          },
          segments: [
            { start: 0, end: seg1End, kind: 'observation' },
            { start: seg1End, end: seg2End, kind: 'visible_text' },
            { start: seg2End, end: photoText.length, kind: 'limitation' },
          ],
          limitations: [
            'Fibre percentages, fabric weight, and customs value cannot be read from a photo.',
          ],
        },
        {
          doc_id: 'doc_ocr_1',
          kind: 'pdf',
          filename: 'scanned_spec.pdf',
          sha256: 'def456',
          received_at: '2026-11-29T12:05:00Z',
          text: 'Scanned page text sample.',
          trusted: false,
          origin: 'pdf',
          page_count: 1,
          media_type: 'application/pdf',
          has_original: false,
          segments: [{ start: 0, end: 'Scanned page text sample.'.length, kind: 'ocr', page: 1 }],
        },
      ];
      bundle.facts.facts = {
        garment_category: {
          name: 'garment_category',
          value: 't_shirt',
          confidence: 0.75,
          method: 'llm',
          sources: [
            {
              doc_id: 'doc_photo_1',
              start: 5,
              end: 23,
              quote: 'crew-neck pullover',
            },
          ],
          note: 'Machine-read from product photo; verify against the original.',
        },
      };
    });

    await page.getByTestId('role-broker').click();
    await page.getByTestId('nav-case').click();
    await expect(page.getByTestId('doc-origin-label').first()).toContainText(
      'Product photo — described by gemini-2.5-flash'
    );
    await expect(page.getByTestId('segment-badge-observation')).toContainText(
      'Model observation — not a supplier statement'
    );
    await expect(page.getByTestId('segment-badge-visible-text')).toContainText(
      'Text visible in photo'
    );
    await expect(page.getByTestId('segment-badge-limitation')).toContainText('Limitation');
    await expect(page.getByTestId('doc-limitations')).toContainText(
      'Fibre percentages, fabric weight, and customs value cannot be read from a photo.'
    );
    await expect(page.getByTestId('view-original-button')).toBeVisible();
    await expect(page.getByTestId('segment-badge-ocr')).toContainText('Experimental OCR, page 1');
    await expect(page.getByTestId('ocr-experimental-notice')).toContainText(
      'Text from scanned PDF pages is optional and may be incomplete or inaccurate.'
    );

    // Verify fact highlight sits at exact character offset inside observation segment
    const highlight = page.locator('[data-fact-names*="garment_category"]');
    await expect(highlight).toHaveText('crew-neck pullover');
  });
});
