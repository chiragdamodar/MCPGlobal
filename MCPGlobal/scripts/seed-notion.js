// scripts/seed-notion.js
// Usage: pnpm install @notionhq/client && pnpm seed:notion
import fs from "fs";
import { Client } from "@notionhq/client";

const token = process.env.NOTION_TOKEN;
const itemsDb = process.env.NOTION_DB_ITEMS;
const suppliersDb = process.env.NOTION_DB_SUPPLIERS;

if (!token || !itemsDb || !suppliersDb) {
  console.error("Set NOTION_TOKEN, NOTION_DB_ITEMS, NOTION_DB_SUPPLIERS in env.");
  process.exit(1);
}

const notion = new Client({ auth: token });
const data = JSON.parse(fs.readFileSync("seeds/seed_data.json", "utf8"));

async function createSupplierPage(s) {
  await notion.pages.create({
    parent: { database_id: suppliersDb },
    properties: {
      Name: { title: [{ text: { content: s.name } }] },
      SupplierID: { rich_text: [{ text: { content: s.id } }] },
      Email: { email: s.contact_email || "" },
      WhatsApp: { rich_text: [{ text: { content: s.contact_whatsapp || "" } }] },
      LeadTimeDays: { number: s.lead_time_days || 1 }
    }
  });
}

async function createItemPage(i) {
  await notion.pages.create({
    parent: { database_id: itemsDb },
    properties: {
      Name: { title: [{ text: { content: i.name } }] },
      SKU: { rich_text: [{ text: { content: i.sku } }] },
      Unit: { select: { name: i.unit || "unit" } },
      ParLevel: { number: i.par_level || 0 },
      CurrentStock: { number: i.current_stock || 0 },
      PricePerUnit: { number: i.price_per_unit || 0 },
      Velocity: { number: i.velocity || 0 }
    }
  });
}

async function run() {
  for (const s of data.suppliers || []) {
    console.log("Creating supplier:", s.name);
    await createSupplierPage(s);
  }
  for (const i of data.items || []) {
    console.log("Creating item:", i.sku);
    await createItemPage(i);
  }
  console.log("Notion seeding complete.");
}

run().catch(err => {
  console.error(err);
  process.exit(1);
});