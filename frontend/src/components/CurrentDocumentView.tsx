interface CurrentDocumentViewProps {
  isRegenerated: boolean;
}

const originalContract = `This Services Agreement is enacted on this date by and between Vendor A and Client B.

[CLAUSE 4: INDEMNITY]
The Vendor agrees to bear infinite, unconditional liability for any downtime, indirect, punitive or consequential damages caused to the client's operation, including but not limited to all foreseeable and unforeseeable losses.

[CLAUSE 9: DISPUTES]
Any dispute arising out of this agreement will be settled by an independent arbitrator chosen by mutual agreement of both corporations, and the law governing this contract shall be determined in accordance with the local jurisdiction of the contracting parties.

Further obligations:
- Termination rights remain broad and unilateral.
- Limitation of liability is excluded under all circumstances.
- Confidentiality obligations are not expressly defined.
- Service levels and SLA credits are under-specified.

The parties acknowledge that this draft is subject to final legal review and standard commercial negotiation before execution.`;

const regeneratedContract = `MUTUAL SERVICES AGREEMENT

1. INDEMNIFICATION
The total aggregated liability of the Vendor under this agreement shall be strictly capped at 100% of the total fees paid in the preceding 12 months, excluding any amounts expressly stated as recoverable through insurance or otherwise permitted under applicable law.

2. DISPUTE RESOLUTION
The place, seat, and venue of arbitration shall be exclusively New Delhi, India, and proceedings shall be conducted in English. Any dispute shall be resolved through arbitration under the Arbitration and Conciliation Act, 1996, as amended.

3. LIABILITY LIMITATION
Except for fraud, willful misconduct, or breach of confidentiality, the total liability of either party shall not exceed the fees paid over the preceding twelve (12) months.

4. CONFIDENTIALITY
The receiving party shall protect the disclosing party's confidential information using reasonable care no less than that used to protect its own confidential information of similar importance.

5. SERVICE PERFORMANCE
Service credits, SLA obligations, and termination triggers shall be subject to the detailed schedules attached as Annexure A and Annexure B, which form an integral part of this agreement.

This revised draft reflects approved compliance amendments and has been aligned with prevailing legal standards and commercial best practices.`;

export function CurrentDocumentView({ isRegenerated }: CurrentDocumentViewProps) {
  const content = isRegenerated ? regeneratedContract : originalContract;

  return (
    <div className="flex h-full min-h-0 flex-1 overflow-hidden">
      <article className="flex h-full min-h-0 w-full flex-col overflow-auto rounded-2xl border border-slate-200 bg-white shadow-sm ring-1 ring-slate-100">
        {/* <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50/80 px-4 py-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-slate-400">Current contract</p>
          </div>
          <Badge variant={isRegenerated ? 'secondary' : 'outline'} className={isRegenerated ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-slate-200 bg-white text-slate-600'}>
            {isRegenerated ? 'Updated draft' : 'Original draft'}
          </Badge>
        </div> */}

        <pre className="flex-1 overflow-auto whitespace-pre-wrap break-words p-5 font-mono text-[12.5px]  text-slate-700">
          {content}
        </pre>
      </article>
    </div>
  );
}
