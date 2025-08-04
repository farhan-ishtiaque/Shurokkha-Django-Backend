// firebase.js
import { initializeApp } from "firebase/app";
import { getFirestore } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyCAjy_k2A_av7SDX2s40j5LDDHo9C23A0U",
  authDomain: "shurokkha-d4430.firebaseapp.com",
  projectId: "shurokkha-d4430",
  storageBucket: "shurokkha-d4430.firebasestorage.app",
  messagingSenderId: "45306577645",
  appId: "1:45306577645:web:32ec70dd09f294073ec2e4"
};

const app = initializeApp(firebaseConfig);
const db = getFirestore(app);

export { db };
