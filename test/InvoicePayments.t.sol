// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Test} from "forge-std/Test.sol";
import {InvoicePayments} from "../contracts/InvoicePayments.sol";
import {IERC20} from "../contracts/interfaces/IERC20.sol";
import {MockUSD8} from "./mocks/MockUSD8.sol";

contract InvoicePaymentsTest is Test {
    MockUSD8 internal token;
    InvoicePayments internal payments;

    address internal merchant = makeAddr("merchant");
    address internal customer = makeAddr("customer");
    address internal stranger = makeAddr("stranger");

    uint256 internal constant AMOUNT = 2_500_000; // 2.5 tUSD8 (6 decimals)
    bytes32 internal refHash = keccak256("ORDER-2026-1206-001");
    uint64 internal dueAt;

    event InvoiceCreated(
        uint256 indexed invoiceId,
        address indexed creator,
        address indexed payee,
        uint256 amount,
        bytes32 referenceHash,
        uint64 dueAt
    );
    event PaymentReceipt(
        uint256 indexed invoiceId, address indexed payer, uint256 amount, bytes32 referenceHash, uint64 paidAt
    );

    function setUp() public {
        token = new MockUSD8();
        payments = new InvoicePayments(IERC20(address(token)));
        dueAt = uint64(block.timestamp + 7 days);
        token.mint(customer, 10_000_000); // 10 tUSD8
    }

    function _create() internal returns (uint256 id) {
        vm.prank(merchant);
        id = payments.createInvoice(merchant, AMOUNT, refHash, dueAt);
    }

    // --- create -----------------------------------------------------------

    function test_createInvoice_storesFieldsAndEmits() public {
        vm.expectEmit(true, true, true, true, address(payments));
        emit InvoiceCreated(1, merchant, merchant, AMOUNT, refHash, dueAt);
        uint256 id = _create();

        assertEq(id, 1);
        assertEq(payments.invoiceCount(), 1);
        InvoicePayments.Invoice memory inv = payments.getInvoice(id);
        assertEq(inv.creator, merchant);
        assertEq(inv.payee, merchant);
        assertEq(inv.amount, AMOUNT);
        assertEq(inv.referenceHash, refHash);
        assertEq(inv.dueAt, dueAt);
        assertTrue(inv.status == InvoicePayments.Status.Open);
        assertFalse(payments.isPaid(id));

        InvoicePayments.Receipt memory r = payments.getReceipt(id);
        assertFalse(r.paid);
        assertEq(r.payer, address(0));
    }

    function test_createInvoice_sequentialIds() public {
        assertEq(_create(), 1);
        assertEq(_create(), 2);
        assertEq(payments.invoiceCount(), 2);
    }

    function test_createInvoice_revertsOnZeroPayee() public {
        vm.expectRevert(InvoicePayments.ZeroPayee.selector);
        payments.createInvoice(address(0), AMOUNT, refHash, dueAt);
    }

    function test_createInvoice_revertsOnZeroAmount() public {
        vm.expectRevert(InvoicePayments.ZeroAmount.selector);
        payments.createInvoice(merchant, 0, refHash, dueAt);
    }

    function test_createInvoice_revertsOnPastDueDate() public {
        uint64 past = uint64(block.timestamp);
        vm.expectRevert(
            abi.encodeWithSelector(InvoicePayments.DueDateInPast.selector, past, block.timestamp)
        );
        payments.createInvoice(merchant, AMOUNT, refHash, past);
    }

    function test_constructor_revertsOnZeroToken() public {
        vm.expectRevert(InvoicePayments.ZeroToken.selector);
        new InvoicePayments(IERC20(address(0)));
    }

    // --- pay --------------------------------------------------------------

    function test_payInvoice_fullAmountSettlesAndEmitsReceipt() public {
        uint256 id = _create();

        vm.startPrank(customer);
        token.approve(address(payments), AMOUNT);
        vm.expectEmit(true, true, false, true, address(payments));
        emit PaymentReceipt(id, customer, AMOUNT, refHash, uint64(block.timestamp));
        payments.payInvoice(id);
        vm.stopPrank();

        assertEq(token.balanceOf(merchant), AMOUNT);
        assertEq(token.balanceOf(customer), 10_000_000 - AMOUNT);
        assertEq(token.balanceOf(address(payments)), 0); // contract never custodies
        assertTrue(payments.isPaid(id));

        InvoicePayments.Receipt memory r = payments.getReceipt(id);
        assertTrue(r.paid);
        assertEq(r.payer, customer);
        assertEq(r.payee, merchant);
        assertEq(r.amount, AMOUNT);
        assertEq(r.referenceHash, refHash);
        assertEq(r.paidAt, uint64(block.timestamp));
    }

    function test_payInvoice_anyoneCanPayOnBehalf() public {
        uint256 id = _create();
        token.mint(stranger, AMOUNT);
        vm.startPrank(stranger);
        token.approve(address(payments), AMOUNT);
        payments.payInvoice(id);
        vm.stopPrank();
        assertEq(payments.getReceipt(id).payer, stranger);
    }

    function test_payInvoice_revertsOnDoublePayment() public {
        uint256 id = _create();
        vm.startPrank(customer);
        token.approve(address(payments), AMOUNT * 2);
        payments.payInvoice(id);
        vm.expectRevert(
            abi.encodeWithSelector(
                InvoicePayments.InvoiceNotOpen.selector, id, InvoicePayments.Status.Paid
            )
        );
        payments.payInvoice(id);
        vm.stopPrank();
    }

    function test_payInvoice_revertsAfterExpiry() public {
        uint256 id = _create();
        vm.warp(dueAt + 1);
        vm.startPrank(customer);
        token.approve(address(payments), AMOUNT);
        vm.expectRevert(
            abi.encodeWithSelector(InvoicePayments.InvoiceExpired.selector, id, dueAt, dueAt + 1)
        );
        payments.payInvoice(id);
        vm.stopPrank();
    }

    function test_payInvoice_succeedsExactlyAtDueDate() public {
        uint256 id = _create();
        vm.warp(dueAt);
        vm.startPrank(customer);
        token.approve(address(payments), AMOUNT);
        payments.payInvoice(id);
        vm.stopPrank();
        assertTrue(payments.isPaid(id));
    }

    /// Amount-mismatch guard: approving less than the invoice amount cannot
    /// settle the invoice (partial payment is impossible).
    function test_payInvoice_revertsOnInsufficientAllowance() public {
        uint256 id = _create();
        vm.startPrank(customer);
        token.approve(address(payments), AMOUNT - 1);
        vm.expectRevert(
            abi.encodeWithSelector(
                InvoicePayments.InsufficientAllowance.selector, customer, AMOUNT - 1, AMOUNT
            )
        );
        payments.payInvoice(id);
        vm.stopPrank();
        assertFalse(payments.isPaid(id));
        assertEq(token.balanceOf(merchant), 0);
    }

    function test_payInvoice_revertsOnInsufficientBalance() public {
        uint256 id = _create();
        address broke = makeAddr("broke");
        vm.startPrank(broke);
        token.approve(address(payments), AMOUNT);
        vm.expectRevert(
            abi.encodeWithSelector(InvoicePayments.InsufficientBalance.selector, broke, 0, AMOUNT)
        );
        payments.payInvoice(id);
        vm.stopPrank();
    }

    function test_payInvoice_revertsOnUnknownInvoice() public {
        vm.expectRevert(abi.encodeWithSelector(InvoicePayments.InvoiceNotFound.selector, 999));
        payments.payInvoice(999);
    }

    // --- reads ------------------------------------------------------------

    function test_getInvoice_revertsOnUnknownInvoice() public {
        vm.expectRevert(abi.encodeWithSelector(InvoicePayments.InvoiceNotFound.selector, 42));
        payments.getInvoice(42);
    }

    function test_getReceipt_revertsOnUnknownInvoice() public {
        vm.expectRevert(abi.encodeWithSelector(InvoicePayments.InvoiceNotFound.selector, 42));
        payments.getReceipt(42);
    }

    function test_isPaid_falseForUnknownInvoice() public {
        assertFalse(payments.isPaid(12345));
    }

    // --- fuzz -------------------------------------------------------------

    function testFuzz_payInvoice_exactAmountAlwaysSettles(uint256 amount, uint64 dueIn) public {
        amount = bound(amount, 1, 1_000_000_000);
        dueIn = uint64(bound(dueIn, 1, 365 days));
        token.mint(customer, amount);

        vm.prank(merchant);
        uint256 id = payments.createInvoice(merchant, amount, refHash, uint64(block.timestamp) + dueIn);

        vm.startPrank(customer);
        token.approve(address(payments), amount);
        payments.payInvoice(id);
        vm.stopPrank();

        assertEq(token.balanceOf(merchant), amount);
        assertTrue(payments.isPaid(id));
    }
}
