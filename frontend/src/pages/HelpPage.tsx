import React, { useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, ChevronDown, HelpCircle, LifeBuoy } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";

export default function HelpPage() {
  const { t } = useI18n();
  const [open, setOpen] = useState<number | null>(0);

  return (
    <div>
      <PageHeader title={t.help.title} subtitle={t.help.subtitle} icon={<HelpCircle size={22} />} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {t.help.cards.map((card: any, i: number) => (
          <Card key={i} pad="p-5">
            <div className="flex items-start gap-3">
              <span className="rounded-xl border border-white/10 bg-white/[0.04] p-2 text-[#7ab4f4]">
                <BookOpen size={17} />
              </span>
              <div>
                <h3 className="text-sm font-semibold leading-snug text-white">{card.title}</h3>
                <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">{card.text}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      <Card className="mt-4" pad="p-0">
        <div className="px-5 pt-5">
          <CardHeader title={t.help.faqTitle} icon={<HelpCircle size={18} />} />
        </div>
        <div className="divide-y divide-white/[0.05] pb-1">
          {t.help.faq.map((item: any, i: number) => {
            const isOpen = open === i;
            return (
              <div key={i}>
                <button
                  type="button"
                  onClick={() => setOpen(isOpen ? null : i)}
                  aria-expanded={isOpen}
                  className="flex w-full items-center justify-between gap-4 px-5 py-3.5 text-left transition hover:bg-white/[0.025]"
                >
                  <span className="text-[13px] font-medium text-slate-200">{item.q}</span>
                  <ChevronDown size={16} className={`shrink-0 text-slate-500 transition-transform ${isOpen ? "rotate-180" : ""}`} />
                </button>
                {isOpen && (
                  <p className="px-5 pb-4 text-[12.5px] leading-relaxed text-slate-400">{item.a}</p>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      <Card className="mt-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="rounded-xl bg-[#264b79]/35 p-2.5 text-[#7ab4f4]">
              <LifeBuoy size={18} />
            </span>
            <div>
              <h3 className="text-sm font-semibold text-white">{t.help.supportTitle}</h3>
              <p className="mt-0.5 max-w-xl text-[12px] leading-relaxed text-slate-400">{t.help.supportText}</p>
            </div>
          </div>
          <Link to="/screenings/new">
            <Button variant="secondary" size="sm">{t.staff.quickStart}</Button>
          </Link>
        </div>
      </Card>

      <p className="mt-4 text-center text-[11px] leading-relaxed text-slate-600">{t.disclaimer.long}</p>
    </div>
  );
}
