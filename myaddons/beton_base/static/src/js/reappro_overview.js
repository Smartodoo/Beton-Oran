/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { useState, onWillStart } from "@odoo/owl";
import { kanbanView } from "@web/views/kanban/kanban_view";
import { KanbanRenderer } from "@web/views/kanban/kanban_renderer";

/**
 * Renderer du kanban "Aperçu du stock" (stock.picking.type) enrichi d'une
 * box d'alertes de réapprovisionnement affichée avant les cartes d'opérations.
 */
export class ReapproKanbanRenderer extends KanbanRenderer {
    static template = "beton_base.ReapproKanbanRenderer";

    setup() {
        super.setup();
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.reappro = useState({ count: 0, toOrder: 0 });
        onWillStart(async () => {
            await this._loadReappro();
        });
    }

    async _loadReappro() {
        try {
            const groups = await this.orm.readGroup(
                "beton.alerte.reappro",
                [["state", "=", "alerte"]],
                ["qte_a_commander:sum"],
                []
            );
            const g = groups && groups.length ? groups[0] : null;
            this.reappro.count = g ? g.__count || 0 : 0;
            this.reappro.toOrder = g ? g.qte_a_commander || 0 : 0;
        } catch (e) {
            this.reappro.count = 0;
            this.reappro.toOrder = 0;
        }
    }

    formatToOrder() {
        return Number(this.reappro.toOrder || 0).toLocaleString("fr-FR", {
            minimumFractionDigits: 0,
            maximumFractionDigits: 2,
        });
    }

    openReappro() {
        this.actionService.doAction("beton_base.action_beton_alerte_reappro");
    }
}

export const reapproKanbanView = {
    ...kanbanView,
    Renderer: ReapproKanbanRenderer,
};

registry.category("views").add("reappro_dashboard_kanban", reapproKanbanView);
