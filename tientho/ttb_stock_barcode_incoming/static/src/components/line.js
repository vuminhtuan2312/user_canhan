/** @odoo-module **/
import { Component } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import LineComponent from "@stock_barcode/components/line";
import { logStockBarcode } from "../barcode_logger_utils";

// patch(LineComponent.prototype, {
//     addRejectQty(delta) {

//     // Chỉ phiếu có ttb_return_request_id (hàng trả lại) mới xử lý
//         const record = this.env.model.record;
//         if (!record || !record.ttb_return_request_id) {
//             return;
//         }
//         // Gọi vào model mới
//         this.env.model.updateLineRejectQty(this.line.virtual_id, delta);
//     },
// });

// export default class LineIncomingComponent extends Component {

//     addQuantity(quantity) {
//         console.log("🟢 LineIncomingComponent addQuantity", quantity);
//         this.env.model.updateLineQty(this.line.virtual_id, quantity);
//     }
// }
// const originalAddQuantity = LineComponent.prototype.addQuantity;

patch(LineComponent.prototype, {
    normalizeBarcodeDisplay(code) {
        return String(code || "")
            .replace(/[\u200B-\u200D\uFEFF]/g, "") // remove zero-width chars
            .trim()
            .replace(/^,+|,+$/g, "");
    },

    normalizeBarcodeKey(code) {
        return this.normalizeBarcodeDisplay(code)
            .replace(/[^0-9A-Za-z]/g, "")
            .toUpperCase();
    },

    get isInventoryCounting() {
        return this.env.model.record?.picking_type_code === "inventory_counting";
    },

    get inventoryAuggesThreshold() {
        const raw = this.env.model.record?.augges_qty_threshold;
        const parsed = Number.parseInt(raw, 10);
        return Number.isFinite(parsed) && parsed >= 0 ? parsed : 20;
    },

    get isInventoryAboveThreshold() {
        return (this.line.augges_qty_before_scan || 0) >= this.inventoryAuggesThreshold;
    },

    get canShowManualEditActions() {
        return !this.isInventoryCounting || this.isInventoryAboveThreshold;
    },

    get displayEditButton() {
        return !this.displayToggleBtn && this.canShowManualEditActions;
    },

    get displayIncrementButton() {
        if (this.isInventoryCounting) {
            return this.isSelected && this.isInventoryAboveThreshold;
        }
        return super.displayIncrementButton;
    },

    get displayFulfillbutton() {
        return super.displayFulfillbutton && !this.isInventoryCounting;
    },

    getDisplayBarcodes(line) {
        if (!line || !line.product_id) {
            return [];
        }
        const product = line.product_id;
        const unique = new Set();
        const result = [];
        const pushCode = (code) => {
            const displayCode = this.normalizeBarcodeDisplay(code);
            const codeKey = this.normalizeBarcodeKey(displayCode);
            if (!displayCode || !codeKey || unique.has(codeKey)) {
                return;
            }
            unique.add(codeKey);
            result.push(displayCode);
        };

        pushCode(product.barcode);
        pushCode(product.barcode_vendor);
        pushCode(product.default_code);

        const barcodeK = String(product.barcode_k || "");
        if (barcodeK) {
            for (const item of barcodeK.split(/[,;\n\r]+/)) {
                pushCode(item);
            }
        }

        return result;
    },

    addRejectQty(delta) {

    // Chỉ phiếu có ttb_return_request_id (hàng trả lại) mới xử lý
        const record = this.env.model.record;
        if (!record || !record.ttb_return_request_id) {
            return;
        }
        // Gọi vào model mới
        this.env.model.updateLineRejectQty(this.line.virtual_id, delta);
    },

    async addQuantity(quantity) {
        const logType = quantity >= 0 ? "increase" : "decrease";
        await logStockBarcode(logType, "", this.env.model.resId, {
            model: "stock.picking",
            product_id: this.line?.product_id?.id || false,
            quantity: quantity,
            message: {
                quantity: quantity,
                line: {...this.line},
                sub_model: "stock.move.line",
            },
        });

        const res = await super.addQuantity(quantity);
        await this.env.model.save()

        return res;

        // if (this.line && this.env.model && this.env.model._markLineAsDirty) {
        //     this.env.model._markLineAsDirty(this.line);
        // }

        // if (this.env.model && this.env.model.save) {
        //     try {

        //         await this.env.model.save({
        //             stayInEdit: true,
        //             reload: false,
        //         });
        //     } catch (e) {
        //         console.warn("⚠️ Autosave failed:", e);
        //     }
        // }

        // if (this.line?.id && this.line?.product_id?.barcode) {
        //      const barcode = this.line.product_id.barcode;
        //      window.dispatchEvent(
        //         new CustomEvent("barcode_scanned", {
        //             detail: { barcode },
        //             bubbles: true,
        //         })
        //     );
        // }
    },

});
