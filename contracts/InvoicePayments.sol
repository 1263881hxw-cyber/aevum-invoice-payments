// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "./interfaces/IERC20.sol";

/// @title InvoicePayments — on-chain invoices settled in tUSD8 on Aevum.
/// @notice A merchant creates an invoice (payee, amount, payment reference,
///         due date). The customer pays the exact invoice amount in tUSD8;
///         funds move straight to the payee and the PaymentReceipt event is
///         the permanent, verifiable receipt both sides can read back.
/// @dev Design notes:
///      - One contract, one token (tUSD8, 6 decimals). No custody: the
///        contract never holds funds, it only pulls via transferFrom.
///      - Status moves Open -> Paid exactly once (checks-effects-interactions:
///        state is written before the token pull, and a failed pull reverts
///        the whole transaction, so an invoice can never be marked Paid
///        without the money moving).
///      - Payment is always for the full invoice amount: payInvoice takes no
///        amount parameter, so partial or over-payment is impossible by
///        construction. Insufficient balance/allowance reverts with a
///        dedicated error instead of a bare token revert.
///      - `referenceHash` binds the invoice to an off-chain reference (order
///        number, remittance info) without putting private data on-chain:
///        store keccak256 of the reference string.
///      - Shanghai-safe: no Cancun opcodes, custom errors only.
contract InvoicePayments {
    enum Status {
        None,
        Open,
        Paid
    }

    struct Invoice {
        address creator; // merchant who issued the invoice
        address payee; // who receives the tUSD8
        uint256 amount; // exact amount due, in tUSD8 base units (6 decimals)
        bytes32 referenceHash; // keccak256 of the off-chain payment reference
        uint64 dueAt; // unix timestamp; payment after this reverts
        Status status;
        address payer; // set on payment
        uint64 paidAt; // set on payment
    }

    struct Receipt {
        bool paid;
        address payer;
        address payee;
        uint256 amount;
        bytes32 referenceHash;
        uint64 paidAt;
    }

    /// @notice The settlement token (tUSD8 on Aevum testnet).
    IERC20 public immutable token;

    uint256 public invoiceCount;
    mapping(uint256 => Invoice) private _invoices;

    event InvoiceCreated(
        uint256 indexed invoiceId,
        address indexed creator,
        address indexed payee,
        uint256 amount,
        bytes32 referenceHash,
        uint64 dueAt
    );

    /// @notice The receipt. Indexers and both parties read settlement state
    ///         from this event; getReceipt mirrors it from storage.
    event PaymentReceipt(
        uint256 indexed invoiceId, address indexed payer, uint256 amount, bytes32 referenceHash, uint64 paidAt
    );

    error ZeroToken();
    error ZeroPayee();
    error ZeroAmount();
    error DueDateInPast(uint64 dueAt, uint256 nowTs);
    error InvoiceNotFound(uint256 invoiceId);
    error InvoiceNotOpen(uint256 invoiceId, Status status);
    error InvoiceExpired(uint256 invoiceId, uint64 dueAt, uint256 nowTs);
    error InsufficientBalance(address payer, uint256 have, uint256 need);
    error InsufficientAllowance(address payer, uint256 have, uint256 need);
    error TransferFailed(uint256 invoiceId);

    constructor(IERC20 token_) {
        if (address(token_) == address(0)) revert ZeroToken();
        token = token_;
    }

    /// @notice Issue a new invoice. Returns the invoice id (sequential, from 1).
    /// @param payee Address that receives the tUSD8 (usually the merchant).
    /// @param amount Exact amount due, in tUSD8 base units (6 decimals).
    /// @param referenceHash keccak256 of the off-chain payment reference.
    /// @param dueAt Unix timestamp after which payment reverts.
    function createInvoice(address payee, uint256 amount, bytes32 referenceHash, uint64 dueAt)
        external
        returns (uint256 invoiceId)
    {
        if (payee == address(0)) revert ZeroPayee();
        if (amount == 0) revert ZeroAmount();
        if (dueAt <= block.timestamp) revert DueDateInPast(dueAt, block.timestamp);

        invoiceId = ++invoiceCount;
        _invoices[invoiceId] = Invoice({
            creator: msg.sender,
            payee: payee,
            amount: amount,
            referenceHash: referenceHash,
            dueAt: dueAt,
            status: Status.Open,
            payer: address(0),
            paidAt: 0
        });

        emit InvoiceCreated(invoiceId, msg.sender, payee, amount, referenceHash, dueAt);
    }

    /// @notice Pay an open invoice in full. The payer must first
    ///         approve(this contract, amount) on tUSD8.
    /// @dev Funds go directly payer -> payee. Emits PaymentReceipt.
    function payInvoice(uint256 invoiceId) external {
        Invoice storage inv = _invoices[invoiceId];
        if (inv.status == Status.None) revert InvoiceNotFound(invoiceId);
        if (inv.status != Status.Open) revert InvoiceNotOpen(invoiceId, inv.status);
        if (block.timestamp > inv.dueAt) revert InvoiceExpired(invoiceId, inv.dueAt, block.timestamp);

        uint256 amount = inv.amount;
        uint256 bal = token.balanceOf(msg.sender);
        if (bal < amount) revert InsufficientBalance(msg.sender, bal, amount);
        uint256 allowed = token.allowance(msg.sender, address(this));
        if (allowed < amount) revert InsufficientAllowance(msg.sender, allowed, amount);

        // Effects before interaction: even if the token had callbacks, the
        // invoice is already Paid and cannot be paid twice. If the pull
        // fails, the revert unwinds this write too.
        inv.status = Status.Paid;
        inv.payer = msg.sender;
        inv.paidAt = uint64(block.timestamp);

        if (!token.transferFrom(msg.sender, inv.payee, amount)) revert TransferFailed(invoiceId);

        emit PaymentReceipt(invoiceId, msg.sender, amount, inv.referenceHash, inv.paidAt);
    }

    /// @notice Full invoice record. Reverts for unknown ids.
    function getInvoice(uint256 invoiceId) external view returns (Invoice memory) {
        Invoice storage inv = _invoices[invoiceId];
        if (inv.status == Status.None) revert InvoiceNotFound(invoiceId);
        return inv;
    }

    /// @notice Settlement receipt for an invoice. `paid` is false while open.
    function getReceipt(uint256 invoiceId) external view returns (Receipt memory) {
        Invoice storage inv = _invoices[invoiceId];
        if (inv.status == Status.None) revert InvoiceNotFound(invoiceId);
        return Receipt({
            paid: inv.status == Status.Paid,
            payer: inv.payer,
            payee: inv.payee,
            amount: inv.amount,
            referenceHash: inv.referenceHash,
            paidAt: inv.paidAt
        });
    }

    /// @notice Convenience status check for UIs and indexers.
    function isPaid(uint256 invoiceId) external view returns (bool) {
        return _invoices[invoiceId].status == Status.Paid;
    }
}
