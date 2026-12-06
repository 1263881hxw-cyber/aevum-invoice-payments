// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Script, console} from "forge-std/Script.sol";
import {InvoicePayments} from "../contracts/InvoicePayments.sol";
import {IERC20} from "../contracts/interfaces/IERC20.sol";

/// @notice Deploys InvoicePayments bound to tUSD8.
///         TOKEN env overrides the token address (defaults to Aevum testnet tUSD8).
///         Run: forge script script/Deploy.s.sol --rpc-url https://rpc-test.qday.info \
///              --broadcast --legacy --private-key $DEPLOYER_KEY
contract Deploy is Script {
    address internal constant TUSD8_AEVUM_TESTNET = 0x456569838f1d43009A91ebA4263147Afd7233483;

    function run() external returns (InvoicePayments payments) {
        address token = vm.envOr("TOKEN", TUSD8_AEVUM_TESTNET);
        vm.startBroadcast();
        payments = new InvoicePayments(IERC20(token));
        vm.stopBroadcast();
        console.log("InvoicePayments deployed at:", address(payments));
        console.log("Bound token:", token);
    }
}
